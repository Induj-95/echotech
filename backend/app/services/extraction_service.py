from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.services.llm_provider_service import LLMProviderService

KNOWN_TECHNOLOGIES = {
    "PostgreSQL", "Postgres", "pgvector", "PgBouncer", "Redis", "FastAPI", "Next.js",
    "TypeScript", "Python", "Docker", "Kubernetes", "Kafka", "Celery", "HikariCP",
    "GraphQL", "gRPC", "REST", "SQLAlchemy", "Alembic", "S3", "Cloudflare R2",
    "Terraform", "Prometheus", "Grafana", "Elasticsearch", "OpenSearch", "RabbitMQ",
    "OAuth2", "JWT", "TLS", "Nginx", "React", "Tailwind", "PyTorch", "OpenAI",
}

STOP_PROPER = {
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December", "The", "This", "That", "However",
    "Note", "Summary", "Decision", "Problem", "Solution", "Action", "Meeting",
    "Project", "Team", "Update", "Report", "Status", "High", "Medium", "Low",
    "Phase", "Section", "Overview", "Context", "Background", "Root", "Cause",
}


class ExtractionService:
    """Extracts structured organizational knowledge, entities, and summaries with minimal token usage."""

    COMPACT_SYSTEM_PROMPT = (
        "Extract structured organizational knowledge as compact JSON with keys: "
        "summary (str <= 60 words), tags (list[str]), "
        "entities (list[{name, type: employee|team|project|technology|event|problem|solution|decision}]), "
        "memories (list[{memory_type: decision|project_update|technical_discussion|event|lesson_learned|unresolved_problem|action_item|solution, "
        "title, content, reasoning, status, alternatives: list[str], evidence: list[str], quote, section}]). "
        "Only state facts directly present in the text."
    )

    def __init__(self) -> None:
        self.llm = LLMProviderService()

    def extract_from_document(
        self,
        title: str,
        raw_text: str,
        chunks: List[Dict[str, Any]],
        project: str,
        team: str,
        author: str,
        db: Optional[Session] = None,
        document_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Batch chunks into a single compact payload (up to ~3500 chars per batch) to minimize LLM calls
        batches: List[str] = []
        buf: List[str] = []
        buf_len = 0
        for ch in chunks:
            snippet = f"[p.{ch['page_number']} | {ch['section_title']}]\n{ch['content']}"
            if buf_len + len(snippet) > 3600 and buf:
                batches.append("\n---\n".join(buf))
                buf = [snippet]
                buf_len = len(snippet)
            else:
                buf.append(snippet)
                buf_len += len(snippet)
        if buf:
            batches.append("\n---\n".join(buf))

        merged: Dict[str, Any] = {
            "summary": "",
            "tags": [],
            "entities": [],
            "memories": [],
        }

        used_remote = False
        for batch_text in batches[:4]:  # Cap remote calls per huge doc; remaining chunks still indexed for retrieval
            prompt = f"Doc: {title} | Project: {project} | Team: {team} | Author: {author}\n\n{batch_text}"
            res = self.llm.complete_json(
                system_prompt=self.COMPACT_SYSTEM_PROMPT,
                user_prompt=prompt,
                operation="extraction",
                task_complexity="extraction",
                db=db,
                document_id=document_id,
            )
            if res:
                used_remote = True
                if not merged["summary"] and res.get("summary"):
                    merged["summary"] = str(res["summary"])
                merged["tags"].extend(res.get("tags") or [])
                merged["entities"].extend(res.get("entities") or [])
                merged["memories"].extend(res.get("memories") or [])

        if used_remote and (merged["memories"] or merged["summary"]):
            merged["tags"] = list(dict.fromkeys([str(t) for t in merged["tags"] if t]))[:12]
            return merged

        # Deterministic Grounded NLP Extraction (when no remote API key is configured or fallback needed)
        return self._extract_deterministic(title, raw_text, chunks, project, team, author)

    def _extract_deterministic(
        self,
        title: str,
        raw_text: str,
        chunks: List[Dict[str, Any]],
        project: str,
        team: str,
        author: str,
    ) -> Dict[str, Any]:
        sentences = self._split_sentences_with_location(chunks, raw_text)
        summary = self._build_summary(sentences, title)
        memories: List[Dict[str, Any]] = []
        entities: Dict[tuple[str, str], str] = {}

        def add_entity(name: str, etype: str) -> None:
            clean = name.strip(" .,;:()[]{}\"'")
            if len(clean) >= 2 and clean not in STOP_PROPER:
                entities[(clean.lower(), etype)] = clean

        if project and project != "General":
            add_entity(project, "project")
        if team:
            add_entity(team, "team")
        if author and author != "Unknown":
            add_entity(author, "employee")

        # Extract technologies mentioned
        tech_hits: List[str] = []
        for tech in KNOWN_TECHNOLOGIES:
            if re.search(rf"\b{re.escape(tech)}\b", raw_text, re.IGNORECASE):
                add_entity(tech, "technology")
                tech_hits.append(tech)

        # Extract speaker names / owners (e.g. "Maya Lin:", "Owner: Raj Patel", "@Elena")
        for m in re.finditer(r"(?:^|\n)(?:\[\d{1,2}:\d{2}\]\s*)?([A-Z][a-z]+\s+[A-Z][a-z]+)\s*:", raw_text):
            add_entity(m.group(1), "employee")
        for m in re.finditer(r"(?:Owner|Lead|Decided by|Approved by|Author|Prepared by)\s*:\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", raw_text):
            add_entity(m.group(1), "employee")

        # Extract named projects ("Project Atlas", "Project Orion", etc.)
        for m in re.finditer(r"\bProject\s+([A-Z][A-Za-z0-9_-]{2,})\b", raw_text):
            add_entity(f"Project {m.group(1)}", "project")

        # Extract named teams ("Platform Team", "Payments Engineering", etc.)
        for m in re.finditer(r"\b([A-Z][A-Za-z0-9&-]+\s+(?:Team|Squad|Group|Guild))\b", raw_text):
            add_entity(m.group(1), "team")

        # Extract structured reasoning / alternatives blocks if present in document
        doc_reasoning = self._extract_labeled_field(raw_text, r"(?:Rationale|Reasoning|Why|Justification)")
        doc_alternatives = self._extract_list_field(raw_text, r"(?:Alternatives\s+Considered|Options\s+Evaluated|Rejected\s+Alternatives)")
        doc_outcome = self._extract_labeled_field(raw_text, r"(?:Outcome|Impact|Result|Aftermath)")

        seen_titles = set()
        for sent_obj in sentences:
            s = sent_obj["text"]
            low = s.lower()
            sec = sent_obj["section"]
            page = sent_obj["page"]

            mtype = None
            status = "active"
            if re.search(r"\b(decided|decision|approved|agreed to|adopted|standardized on|chosen|selected|deprecated|superseded|switched from|migrated from)\b", low):
                mtype = "decision"
                if re.search(r"\b(superseded|deprecated|reverted|replaced|changed)\b", low):
                    status = "superseded"
            elif re.search(r"(?:\b(?:resolved by|mitigated by|solution|fixed by|root fix|workaround|remediation|solved by|implemented .* to fix)\b|(?:solution|resolution|fix)\s*:)", low):
                mtype = "solution"
                status = "resolved"
            elif re.search(r"(?:\b(?:outage\w*|incident\w*|bottleneck\w*|exhaust\w*|saturat\w*|fail\w*|timeout\w*|spike\w*|latency|bug\w*|regression\w*|unresolved|blocked)\b|(?:issue|problem|incident|root cause)\s*:)", low):
                mtype = "unresolved_problem"
                if re.search(r"\b(resolved|fixed|mitigated)\b", low):
                    status = "resolved"
            elif re.search(r"(?:\b(?:action item|todo|follow-up|next step|assigned to|will implement)\b|owner\s*:)", low):
                mtype = "action_item"
            elif re.search(r"(?:\b(?:lesson learned|takeaway\w*|postmortem|retrospective|in hindsight|never again)\b|lesson\s*:)", low):
                mtype = "lesson_learned"
            elif re.search(r"\b(launched|released|deployed|kickoff|milestone|migrated on)\b", low):
                mtype = "event"
            elif re.search(r"(?:\b(?:update|progress|sprint|completed)\b|status\s*:)", low):
                mtype = "project_update"

            if mtype:
                short_title = self._make_title(s, sec)
                key = (mtype, short_title.lower()[:60])
                if key in seen_titles:
                    continue
                seen_titles.add(key)

                # Grab local reasoning context from neighboring sentence if available
                local_reason = doc_reasoning
                if not local_reason:
                    reason_match = re.search(r"\b(?:because|due to|since|in order to|to prevent)\b(.+)", s, re.IGNORECASE)
                    if reason_match:
                        local_reason = reason_match.group(0).strip()

                memories.append({
                    "memory_type": mtype,
                    "title": short_title,
                    "content": s,
                    "reasoning": local_reason,
                    "status": status,
                    "alternatives": doc_alternatives if mtype == "decision" else [],
                    "evidence": [doc_outcome] if doc_outcome else [],
                    "quote": s[:280],
                    "section": sec,
                    "page_number": page,
                    "chunk_id": sent_obj.get("chunk_id"),
                })

                if mtype in {"decision", "problem", "unresolved_problem", "solution", "event"}:
                    etype = "problem" if mtype == "unresolved_problem" else mtype
                    add_entity(short_title[:80], etype)

        # Ensure at least one project_update / historical_fact memory item per document
        if not memories and sentences:
            first = sentences[0]
            memories.append({
                "memory_type": "historical_fact",
                "title": title[:120],
                "content": summary or first["text"],
                "reasoning": "",
                "status": "active",
                "alternatives": [],
                "evidence": [],
                "quote": first["text"][:280],
                "section": first["section"],
                "page_number": first["page"],
                "chunk_id": first.get("chunk_id"),
            })

        tags = list(dict.fromkeys(tech_hits + [project, team]))[:12]
        entity_list = [{"name": name, "type": etype} for (_k, etype), name in entities.items()]
        return {
            "summary": summary,
            "tags": [t for t in tags if t],
            "entities": entity_list,
            "memories": memories[:20],
        }

    @staticmethod
    def _split_sentences_with_location(chunks: List[Dict[str, Any]], raw_text: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        source_items = chunks if chunks else [{"content": raw_text, "page_number": 1, "section_title": "Main", "id": None}]
        for ch in source_items:
            parts = re.split(r"(?<=[.!?])\s+|\n+", ch["content"])
            for p in parts:
                clean = p.strip(" -*\t\r\n")
                if len(clean) >= 24:
                    out.append({
                        "text": clean,
                        "page": ch.get("page_number", 1),
                        "section": ch.get("section_title", "Main"),
                        "chunk_id": ch.get("id"),
                    })
        return out

    @staticmethod
    def _build_summary(sentences: List[Dict[str, Any]], title: str) -> str:
        if not sentences:
            return title
        picked = [s["text"] for s in sentences[:3]]
        joined = " ".join(picked)
        return joined[:480] + ("..." if len(joined) > 480 else "")

    @staticmethod
    def _make_title(sentence: str, section: str) -> str:
        cleaned = re.sub(r"^(?:Decision|Issue|Problem|Solution|Resolution|Action Item|Lesson Learned)\s*:\s*", "", sentence, flags=re.IGNORECASE)
        words = cleaned.split()
        head = " ".join(words[:12]).rstrip(".,;:")
        if len(words) > 12:
            head += "..."
        return head or section

    @staticmethod
    def _extract_labeled_field(text: str, label_pattern: str) -> str:
        m = re.search(rf"(?:^|\n)\s*{label_pattern}\s*:\s*(.+)", text, re.IGNORECASE)
        return m.group(1).strip() if m else ""

    @staticmethod
    def _extract_list_field(text: str, label_pattern: str) -> List[str]:
        m = re.search(rf"(?:^|\n)\s*{label_pattern}\s*:\s*(.+)", text, re.IGNORECASE)
        if not m:
            return []
        raw = m.group(1).strip()
        return [x.strip() for x in re.split(r"[;|,]", raw) if x.strip()][:5]
