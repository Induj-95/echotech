from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session

from app.core.runtime_config import get_runtime_ai_config
from app.models.discovery import ForgottenDiscovery
from app.models.document import Document
from app.models.knowledge import MemoryItem
from app.services.embedding_service import EmbeddingService, cosine_similarity
from app.services.llm_provider_service import LLMProviderService


def _concept_tokens(text: str) -> Set[str]:
    from app.services.embedding_service import _TOKEN_TO_CONCEPTS, _normalize_token
    import re

    toks = re.findall(r"[a-zA-Z0-9_+#.-]{3,}", text.lower())
    out: Set[str] = set()
    for t in toks:
        st = _normalize_token(t)
        out.add(st)
        for c in _TOKEN_TO_CONCEPTS.get(t, []) + _TOKEN_TO_CONCEPTS.get(st, []):
            out.add(f"concept:{c}")
    return out


class DiscoveryService:
    """Signature Feature: Proactive Forgotten Knowledge Discovery Engine.

    Monitors newly ingested organizational knowledge, scans historical organizational memory
    across projects and teams, scores multi-factor relevance (semantic, entity overlap,
    contextual problem-solution pairing, recency), and explains why historical knowledge matters.
    """

    EXPLAIN_SYSTEM_PROMPT = (
        "You are Project Echo's Forgotten Knowledge Discovery engine. "
        "Given a current organizational document/problem and a historical record from another project or earlier time, "
        "write a concise 2-sentence explanation of why the historical knowledge is relevant and one actionable recommendation."
    )

    def __init__(self) -> None:
        self.embedder = EmbeddingService()
        self.llm = LLMProviderService()

    def run_discovery_for_document(self, db: Session, trigger_doc: Document) -> List[ForgottenDiscovery]:
        trigger_memories = (
            db.query(MemoryItem)
            .filter(MemoryItem.document_id == trigger_doc.id)
            .all()
        )
        if not trigger_memories:
            return []

        # Fetch historical memories from OTHER documents (prioritize cross-project or older docs)
        historical_memories = (
            db.query(MemoryItem)
            .join(Document, MemoryItem.document_id == Document.id)
            .filter(
                MemoryItem.document_id != trigger_doc.id,
                Document.status == "completed",
            )
            .all()
        )
        if not historical_memories:
            return []

        hist_doc_ids = {m.document_id for m in historical_memories}
        hist_docs = {
            d.id: d for d in db.query(Document).filter(Document.id.in_(hist_doc_ids)).all()
        }

        created: List[ForgottenDiscovery] = []
        seen_pairs: Set[tuple[str, str]] = set()
        now = datetime.now(timezone.utc)

        for t_mem in trigger_memories:
            t_vec = t_mem.embedding or self.embedder.embed_query(f"{t_mem.title}. {t_mem.content}", db=db)
            t_concepts = _concept_tokens(f"{t_mem.title} {t_mem.content} {' '.join(trigger_doc.tags or [])}")

            candidates: List[Dict[str, Any]] = []
            for h_mem in historical_memories:
                h_doc = hist_docs.get(h_mem.document_id)
                if not h_doc:
                    continue

                # Avoid matching documents from the exact same timestamp/project unless historical (> 7 days older)
                t_dt = trigger_doc.document_date.replace(tzinfo=timezone.utc) if trigger_doc.document_date.tzinfo is None else trigger_doc.document_date
                h_dt = h_doc.document_date.replace(tzinfo=timezone.utc) if h_doc.document_date.tzinfo is None else h_doc.document_date
                age_gap_days = (t_dt - h_dt).total_seconds() / 86400.0
                cross_project = h_doc.project != trigger_doc.project
                cross_team = h_doc.team != trigger_doc.team

                if not cross_project and age_gap_days < 7.0:
                    continue

                h_vec = h_mem.embedding or self.embedder.embed_query(f"{h_mem.title}. {h_mem.content}", db=db)
                sem_score = max(0.0, min(1.0, cosine_similarity(t_vec, h_vec)))

                h_concepts = _concept_tokens(f"{h_mem.title} {h_mem.content} {' '.join(h_doc.tags or [])}")
                union = t_concepts | h_concepts
                overlap_tokens = t_concepts & h_concepts
                entity_overlap_score = min(1.0, (len(overlap_tokens) / max(1, min(len(t_concepts), len(h_concepts)))) * 1.15) if union else 0.0

                # Contextual pairing score: new problem -> historical solution/lesson/decision gets strong boost
                context_score = 0.25
                discovery_type = "related_discussion"
                if t_mem.memory_type in {"unresolved_problem", "project_update", "technical_discussion", "action_item"}:
                    if h_mem.memory_type == "solution":
                        context_score = 1.0
                        discovery_type = "reusable_solution"
                    elif h_mem.memory_type == "lesson_learned":
                        context_score = 0.90
                        discovery_type = "historical_lesson"
                    elif h_mem.memory_type == "decision":
                        context_score = 0.80
                        discovery_type = "forgotten_decision"
                    elif h_mem.memory_type == "unresolved_problem":
                        context_score = 0.72
                        discovery_type = "repeated_problem"
                elif t_mem.memory_type == "decision" and h_mem.memory_type == "decision":
                    context_score = 0.78
                    discovery_type = "forgotten_decision"
                elif h_mem.memory_type == "historical_fact":
                    context_score = 0.65
                    discovery_type = "unused_knowledge"

                if cross_project:
                    context_score = min(1.0, context_score + 0.1)

                # Recency score: historical knowledge between 14 days and 365 days is prime "forgotten" window
                age_from_now = max(0.0, (now - h_dt).total_seconds() / 86400.0)
                recency_score = math.exp(-age_from_now / 365.0)

                relevance = (
                    0.44 * sem_score
                    + 0.26 * entity_overlap_score
                    + 0.22 * context_score
                    + 0.08 * recency_score
                )

                # Guardrail: avoid presenting weak similarities as confirmed matches
                if relevance < 0.44 or (sem_score < 0.26 and entity_overlap_score < 0.22):
                    continue

                shared_readable = sorted([tok.replace("concept:", "") for tok in overlap_tokens if len(tok) > 3])[:8]
                candidates.append({
                    "h_mem": h_mem,
                    "h_doc": h_doc,
                    "discovery_type": discovery_type,
                    "sem_score": round(sem_score, 4),
                    "entity_overlap_score": round(entity_overlap_score, 4),
                    "recency_score": round(recency_score, 4),
                    "context_score": round(context_score, 4),
                    "relevance": round(relevance, 4),
                    "shared": shared_readable,
                    "cross_project": cross_project,
                    "cross_team": cross_team,
                    "age_gap_days": max(0, int(age_gap_days)),
                })

            candidates.sort(key=lambda c: c["relevance"], reverse=True)
            for cand in candidates[:2]:
                pair_key = (trigger_doc.id, cand["h_doc"].id)
                if pair_key in seen_pairs:
                    continue
                # Avoid duplicate DB records on retries
                existing = (
                    db.query(ForgottenDiscovery)
                    .filter(
                        ForgottenDiscovery.trigger_document_id == trigger_doc.id,
                        ForgottenDiscovery.historical_document_id == cand["h_doc"].id,
                    )
                    .first()
                )
                if existing:
                    continue
                seen_pairs.add(pair_key)

                h_doc = cand["h_doc"]
                h_mem = cand["h_mem"]
                explanation, recommendation = self._build_explanation(
                    trigger_doc=trigger_doc,
                    t_mem=t_mem,
                    h_doc=h_doc,
                    h_mem=h_mem,
                    cand=cand,
                    db=db,
                )

                citations = [
                    {
                        "role": "current_context",
                        "document_id": trigger_doc.id,
                        "document_title": trigger_doc.title,
                        "project": trigger_doc.project,
                        "team": trigger_doc.team,
                        "date": trigger_doc.document_date.isoformat(),
                        "page_number": (t_mem.source_ref or {}).get("page_number", 1),
                        "section_title": (t_mem.source_ref or {}).get("section_title", "Main"),
                        "quote": t_mem.content[:240],
                    },
                    {
                        "role": "historical_discovery",
                        "document_id": h_doc.id,
                        "document_title": h_doc.title,
                        "project": h_doc.project,
                        "team": h_doc.team,
                        "date": h_doc.document_date.isoformat(),
                        "page_number": (h_mem.source_ref or {}).get("page_number", 1),
                        "section_title": (h_mem.source_ref or {}).get("section_title", "Main"),
                        "quote": h_mem.content[:260],
                    },
                ]

                title = f"{h_doc.project} historical {cand['discovery_type'].replace('_', ' ')}: {h_mem.title[:90]}"
                disc = ForgottenDiscovery(
                    trigger_document_id=trigger_doc.id,
                    trigger_memory_id=t_mem.id,
                    historical_document_id=h_doc.id,
                    historical_memory_id=h_mem.id,
                    discovery_type=cand["discovery_type"],
                    title=title[:500],
                    summary=h_mem.content[:400],
                    explanation=explanation,
                    recommendation=recommendation,
                    semantic_score=cand["sem_score"],
                    entity_overlap_score=cand["entity_overlap_score"],
                    recency_score=cand["recency_score"],
                    context_score=cand["context_score"],
                    relevance_score=cand["relevance"],
                    shared_entities=cand["shared"],
                    citations=citations,
                    status="new",
                    project=trigger_doc.project,
                    team=trigger_doc.team,
                    is_demo=trigger_doc.is_demo,
                )
                db.add(disc)
                created.append(disc)

        db.commit()
        return created

    def _build_explanation(
        self,
        trigger_doc: Document,
        t_mem: MemoryItem,
        h_doc: Document,
        h_mem: MemoryItem,
        cand: Dict[str, Any],
        db: Session,
    ) -> tuple[str, str]:
        rt = get_runtime_ai_config(db)
        remote = None
        if rt.quality_mode != "economy" and rt.ai_provider != "local":
            prompt = (
                f"Current ({trigger_doc.project} / {trigger_doc.team}): {t_mem.title} — {t_mem.content[:260]}\n"
                f"Historical ({h_doc.project} / {h_doc.team}, {h_doc.document_date.strftime('%Y-%m-%d')}): "
                f"{h_mem.title} — {h_mem.content[:300]}\n"
                f"Shared: {', '.join(cand['shared'][:6])}"
            )
            remote = self.llm.complete_text(
                system_prompt=self.EXPLAIN_SYSTEM_PROMPT,
                user_prompt=prompt,
                operation="discovery_explain",
                task_complexity="extraction",
                db=db,
                document_id=trigger_doc.id,
            )
        if remote:
            parts = remote.strip().split("\n", 1)
            return parts[0], (parts[1].strip() if len(parts) > 1 else f"Review '{h_doc.title}' and adapt its approach for {trigger_doc.project}.")

        shared_str = ", ".join(cand["shared"][:5]) if cand["shared"] else "core architectural concepts"
        gap_str = f"{cand['age_gap_days']} days earlier" if cand["age_gap_days"] > 0 else "previously"
        scope_str = (
            f"an unrelated project ({h_doc.project}, {h_doc.team})"
            if cand["cross_project"]
            else f"earlier work in {h_doc.project}"
        )
        explanation = (
            f"Project Echo identified a high-relevance connection ({int(cand['relevance'] * 100)}%) between "
            f"'{trigger_doc.title}' in {trigger_doc.project} and '{h_doc.title}' from {scope_str} "
            f"documented {gap_str}. Both share patterns around {shared_str}: "
            f"{h_mem.content[:220]}"
        )
        recommendation = (
            f"Evaluate applying the documented {h_mem.memory_type.replace('_', ' ')} from "
            f"'{h_doc.title}' ({h_doc.project}) before building a new workaround in {trigger_doc.project}."
        )
        return explanation, recommendation
