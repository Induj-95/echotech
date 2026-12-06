from __future__ import annotations

import math
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.runtime_config import get_runtime_ai_config
from app.models.document import Document, DocumentChunk
from app.models.knowledge import ChatMessage, ChatSession
from app.models.user import User
from app.services.authentication_service import AuthenticationService
from app.services.embedding_service import EmbeddingService, cosine_similarity
from app.services.llm_provider_service import LLMProviderService, compress_context

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "will", "would", "could", "should", "can", "may", "might", "to", "of",
    "in", "for", "on", "with", "at", "by", "from", "as", "into", "about", "that", "this", "what",
    "which", "who", "whom", "when", "where", "why", "how", "and", "or", "but", "if", "not", "it",
    "its", "they", "them", "their", "we", "our", "you", "your", "any", "all", "there", "me", "us",
}


def _tokenize_keywords(text: str) -> List[str]:
    tokens = re.findall(r"[a-zA-Z0-9_+#.-]{2,}", text.lower())
    return [t for t in tokens if t not in STOPWORDS]


class RetrievalService:
    """Hybrid search (pgvector/cosine semantic + keyword BM25 + metadata filtering) and grounded RAG."""

    RAG_SYSTEM_PROMPT = (
        "You are Project Echo, an organizational memory assistant. "
        "Answer ONLY using the provided evidence snippets. Cite sources inline as [1], [2], etc. "
        "Explain historical context and cross-project connections when relevant. "
        "If the evidence is insufficient, say so explicitly without guessing."
    )

    def __init__(self) -> None:
        self.settings = get_settings()
        self.embedder = EmbeddingService()
        self.llm = LLMProviderService()

    def hybrid_search(
        self,
        db: Session,
        user: User,
        query: str,
        project: Optional[str] = None,
        team: Optional[str] = None,
        person: Optional[str] = None,
        source_type: Optional[str] = None,
        category: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        top_k: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        k = top_k or get_runtime_ai_config(db).retrieval_top_k
        accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, user))
        if not accessible_ids:
            return []

        doc_q = db.query(Document).filter(
            Document.id.in_(accessible_ids),
            Document.status == "completed",
        )
        if project:
            doc_q = doc_q.filter(Document.project.ilike(f"%{project}%"))
        if team:
            doc_q = doc_q.filter(Document.team.ilike(f"%{team}%"))
        if person:
            doc_q = doc_q.filter(Document.author.ilike(f"%{person}%"))
        if source_type:
            doc_q = doc_q.filter(Document.source_type == source_type)
        if category:
            doc_q = doc_q.filter(Document.category.ilike(f"%{category}%"))
        if date_from:
            doc_q = doc_q.filter(Document.document_date >= date_from)
        if date_to:
            doc_q = doc_q.filter(Document.document_date <= date_to)

        docs = doc_q.all()
        if not docs:
            return []
        doc_map = {d.id: d for d in docs}

        query_vec = self.embedder.embed_query(query, db=db)
        q_terms = _tokenize_keywords(query)
        q_term_set = set(q_terms)

        # Native pgvector path when running on PostgreSQL
        candidate_chunks: List[Tuple[DocumentChunk, Optional[float]]] = []
        if self.settings.is_postgres:
            try:
                dist_expr = DocumentChunk.embedding.cosine_distance(query_vec)
                rows = (
                    db.query(DocumentChunk, (1.0 - dist_expr).label("sem_sim"))
                    .filter(DocumentChunk.document_id.in_(list(doc_map.keys())))
                    .order_by(dist_expr)
                    .limit(max(k * 4, 32))
                    .all()
                )
                candidate_chunks = [(ch, float(sim or 0.0)) for ch, sim in rows]
            except Exception:
                candidate_chunks = []

        if not candidate_chunks:
            all_chunks = (
                db.query(DocumentChunk)
                .filter(DocumentChunk.document_id.in_(list(doc_map.keys())))
                .all()
            )
            candidate_chunks = [(ch, None) for ch in all_chunks]

        now = datetime.now(timezone.utc)
        scored: List[Dict[str, Any]] = []
        for ch, pre_sem in candidate_chunks:
            doc = doc_map.get(ch.document_id)
            if not doc or ch.version_number != doc.current_version:
                continue

            sem_score = pre_sem if pre_sem is not None else (
                cosine_similarity(query_vec, ch.embedding) if ch.embedding else 0.0
            )
            sem_score = max(0.0, min(1.0, sem_score))

            # Keyword BM25-like scoring
            doc_text_low = f"{doc.title} {ch.section_title} {ch.content}".lower()
            kw_hits = 0.0
            if q_term_set:
                for term in q_term_set:
                    cnt = doc_text_low.count(term)
                    if cnt > 0:
                        kw_hits += 1.0 + 0.35 * min(cnt - 1, 3)
                kw_score = min(1.0, kw_hits / max(len(q_term_set), 1))
                # Exact phrase boost
                if len(q_terms) >= 2 and " ".join(q_terms[:3]) in doc_text_low:
                    kw_score = min(1.0, kw_score + 0.2)
            else:
                kw_score = 0.0

            # Recency factor (mild, 0.0 to 1.0 over 365 days)
            doc_dt = doc.document_date
            if doc_dt.tzinfo is None:
                doc_dt = doc_dt.replace(tzinfo=timezone.utc)
            age_days = max(0.0, (now - doc_dt).total_seconds() / 86400.0)
            recency_score = math.exp(-age_days / 240.0)

            hybrid_score = 0.58 * sem_score + 0.34 * kw_score + 0.08 * recency_score
            if hybrid_score < 0.12 and kw_score == 0.0:
                continue

            scored.append({
                "chunk_id": ch.id,
                "document_id": doc.id,
                "document_title": doc.title,
                "source_type": doc.source_type,
                "project": doc.project,
                "team": doc.team,
                "category": doc.category,
                "author": doc.author,
                "document_date": doc.document_date.isoformat(),
                "page_number": ch.page_number,
                "section_title": ch.section_title,
                "content": ch.content,
                "quote": ch.content[:280].strip(),
                "semantic_score": round(sem_score, 4),
                "keyword_score": round(kw_score, 4),
                "score": round(hybrid_score, 4),
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:k]

    def answer_query(
        self,
        db: Session,
        user: User,
        query: str,
        session_id: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        t_start = time.perf_counter()
        filters = filters or {}
        # Load or create chat session
        session: Optional[ChatSession] = None
        history_messages: List[ChatMessage] = []
        if session_id:
            session = (
                db.query(ChatSession)
                .filter(ChatSession.id == session_id, ChatSession.user_id == user.id)
                .first()
            )
        if session is None:
            session = ChatSession(user_id=user.id, title=query[:80], filters_json=filters)
            db.add(session)
            db.flush()
        else:
            history_messages = (
                db.query(ChatMessage)
                .filter(ChatMessage.session_id == session.id)
                .order_by(ChatMessage.created_at.asc())
                .limit(8)
                .all()
            )

        # Contextual follow-up expansion: if query is short or anaphoric ("why?", "what happened next?", "who decided that?")
        effective_query = query
        if history_messages and (
            len(query.split()) <= 7
            or re.search(r"\b(it|that|they|this|why|later|changed|who|afterward|more)\b", query.lower())
        ):
            last_user = next((m.content for m in reversed(history_messages) if m.role == "user"), "")
            if last_user and last_user.lower() != query.lower():
                effective_query = f"{last_user} — Follow-up: {query}"

        date_from = self._parse_iso(filters.get("date_from"))
        date_to = self._parse_iso(filters.get("date_to"))

        rt = get_runtime_ai_config(db)
        hits = self.hybrid_search(
            db=db,
            user=user,
            query=effective_query,
            project=filters.get("project"),
            team=filters.get("team"),
            person=filters.get("person"),
            source_type=filters.get("source_type"),
            category=filters.get("category"),
            date_from=date_from,
            date_to=date_to,
            top_k=rt.retrieval_top_k,
        )

        # Save user message
        db.add(ChatMessage(session_id=session.id, role="user", content=query))

        # Anti-hallucination gate: check if evidence actually supports the query
        q_keywords = set(_tokenize_keywords(effective_query))
        top_score = hits[0]["score"] if hits else 0.0
        has_keyword_grounding = any(
            h["keyword_score"] > 0.14 or h["semantic_score"] > 0.34 for h in hits
        )

        if not hits or top_score < 0.20 or (q_keywords and not has_keyword_grounding):
            refusal = (
                "Insufficient evidence in Project Echo's organizational memory to answer this question reliably. "
                "No matching records or verified citations were found within your accessible projects and teams. "
                "Try broadening your filters or ingesting relevant documents into the Knowledge Vault."
            )
            assistant_msg = ChatMessage(
                session_id=session.id,
                role="assistant",
                content=refusal,
                citations_json=[],
                follow_ups_json=[
                    "Which projects and documents are currently indexed in the vault?",
                    "Show recent organizational decisions across accessible teams",
                ],
                confidence=0.0,
                insufficient_evidence=True,
            )
            db.add(assistant_msg)
            db.commit()
            return {
                "session_id": session.id,
                "message_id": assistant_msg.id,
                "answer": refusal,
                "citations": [],
                "follow_up_questions": assistant_msg.follow_ups_json,
                "confidence": 0.0,
                "insufficient_evidence": True,
                "evidence_count": 0,
            }

        compressed = compress_context(hits, rt.context_max_tokens)
        citations = []
        evidence_blocks = []
        for idx, item in enumerate(compressed, start=1):
            citations.append({
                "index": idx,
                "document_id": item["document_id"],
                "document_title": item["document_title"],
                "source_type": item["source_type"],
                "project": item["project"],
                "team": item["team"],
                "author": item["author"],
                "document_date": item["document_date"],
                "page_number": item["page_number"],
                "section_title": item["section_title"],
                "quote": item["quote"],
                "score": item["score"],
            })
            evidence_blocks.append(
                f"[{idx}] Doc: {item['document_title']} (Project: {item['project']}, Team: {item['team']}, "
                f"Date: {item['document_date'][:10]}, p.{item['page_number']} - {item['section_title']})\n"
                f"{item['content']}"
            )

        history_str = ""
        if history_messages:
            recent = history_messages[-4:]
            history_str = "Prior turns:\n" + "\n".join(f"{m.role}: {m.content[:220]}" for m in recent) + "\n\n"

        prompt = (
            f"{history_str}Question: {query}\n\n"
            f"Retrieved Evidence:\n" + "\n\n".join(evidence_blocks)
        )
        remote_answer = self.llm.complete_text(
            system_prompt=self.RAG_SYSTEM_PROMPT,
            user_prompt=prompt,
            operation="rag_answer",
            task_complexity="reasoning",
            db=db,
        )

        if remote_answer:
            answer_text = remote_answer
        else:
            answer_text = self._synthesize_grounded_local_answer(query, compressed)

        follow_ups = self._build_follow_ups(query, compressed)
        confidence = round(min(0.98, max(0.35, sum(h["score"] for h in compressed[:3]) / min(3, len(compressed)) * 1.15)), 2)
        groundedness = self._evaluate_groundedness(answer_text, compressed)
        latency_ms = int((time.perf_counter() - t_start) * 1000)

        assistant_msg = ChatMessage(
            session_id=session.id,
            role="assistant",
            content=answer_text,
            citations_json=citations,
            follow_ups_json=follow_ups,
            confidence=confidence,
            insufficient_evidence=False,
        )
        db.add(assistant_msg)
        db.commit()

        return {
            "session_id": session.id,
            "message_id": assistant_msg.id,
            "answer": answer_text,
            "citations": citations,
            "follow_up_questions": follow_ups,
            "confidence": confidence,
            "groundedness_score": groundedness,
            "latency_ms": latency_ms,
            "insufficient_evidence": False,
            "evidence_count": len(citations),
        }

    @staticmethod
    def _evaluate_groundedness(answer_text: str, chunks: List[Dict[str, Any]]) -> float:
        ev_tokens = set(_tokenize_keywords(" ".join(c["content"] for c in chunks)))
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", answer_text) if len(s.strip()) >= 15]
        if not sents or not ev_tokens:
            return 0.0
        grounded = 0
        for s in sents:
            s_toks = set(_tokenize_keywords(s))
            if not s_toks:
                continue
            overlap = len(s_toks & ev_tokens) / len(s_toks)
            if overlap >= 0.45 or re.search(r"\[\d+\]", s):
                grounded += 1
        return round(grounded / len(sents), 2)

    @staticmethod
    def _synthesize_grounded_local_answer(query: str, chunks: List[Dict[str, Any]]) -> str:
        q_terms = set(_tokenize_keywords(query))
        scored_sentences: List[Tuple[float, int, str, Dict[str, Any]]] = []

        for idx, ch in enumerate(chunks, start=1):
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", ch["content"]) if len(s.strip()) >= 20]
            for s in sents:
                s_terms = set(_tokenize_keywords(s))
                overlap = len(q_terms & s_terms) / max(1, len(q_terms)) if q_terms else 0.0
                rank = 0.55 * ch["score"] + 0.45 * overlap
                scored_sentences.append((rank, idx, s, ch))

        scored_sentences.sort(key=lambda x: x[0], reverse=True)
        selected: List[Tuple[int, str, Dict[str, Any]]] = []
        seen_text = set()
        for _rank, idx, s, ch in scored_sentences:
            norm = s.lower()[:90]
            if norm in seen_text:
                continue
            seen_text.add(norm)
            selected.append((idx, s, ch))
            if len(selected) >= 5:
                break

        projects = list(dict.fromkeys(ch["project"] for ch in chunks))
        lines = [
            f"**Grounded Synthesis across {len(chunks)} source excerpt(s)** "
            f"(Projects: {', '.join(projects)}):\n"
        ]
        for idx, s, ch in selected:
            lines.append(f"- {s} [{idx}]")

        if len(projects) > 1:
            lines.append(
                f"\n**Cross-Project Context:** Relevant evidence spans multiple projects "
                f"({', '.join(projects)}), connecting historical context with current records."
            )
        return "\n".join(lines)

    @staticmethod
    def _build_follow_ups(query: str, chunks: List[Dict[str, Any]]) -> List[str]:
        projects = list(dict.fromkeys(ch["project"] for ch in chunks))
        follow_ups: List[str] = []
        if projects:
            follow_ups.append(f"What key decisions were made in {projects[0]} and why?")
        if len(projects) > 1:
            follow_ups.append(f"How do findings in {projects[0]} compare with {projects[1]}?")
        follow_ups.append("Are there any conflicting or outdated records related to this topic?")
        return follow_ups[:3]

    @staticmethod
    def _parse_iso(val: Optional[str]) -> Optional[datetime]:
        if not val:
            return None
        try:
            return datetime.fromisoformat(val.replace("Z", "+00:00"))
        except Exception:
            return None
