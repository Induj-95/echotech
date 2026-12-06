from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.decision import DecisionRecord
from app.models.document import Document
from app.models.knowledge import MemoryItem
from app.services.embedding_service import EmbeddingService, cosine_similarity


class DecisionIntelligenceService:
    """Tracks chronological decision history, rationale, alternatives, evidence, and supersession."""

    def __init__(self) -> None:
        self.embedder = EmbeddingService()

    def record_decisions_from_memories(
        self,
        db: Session,
        doc: Document,
        memories: List[MemoryItem],
        extracted_raw: List[Dict[str, Any]],
    ) -> List[DecisionRecord]:
        raw_by_title = {str(x.get("title") or "")[:120]: x for x in extracted_raw}
        existing_decisions = (
            db.query(DecisionRecord)
            .filter(DecisionRecord.project == doc.project, DecisionRecord.document_id != doc.id)
            .order_by(DecisionRecord.decided_at.desc())
            .all()
        )

        created: List[DecisionRecord] = []
        for mem in memories:
            if mem.memory_type != "decision":
                continue

            raw = raw_by_title.get(mem.title[:120], {})
            citations = [mem.source_ref] if mem.source_ref else []
            dec = DecisionRecord(
                document_id=doc.id,
                memory_item_id=mem.id,
                title=mem.title,
                decision_summary=mem.content,
                decision_maker=doc.author or "Engineering Leadership",
                team=doc.team,
                project=doc.project,
                decided_at=doc.document_date,
                reasoning=mem.reasoning or "Documented in source artifact.",
                alternatives_considered=list(raw.get("alternatives") or []),
                supporting_evidence=list(raw.get("evidence") or []),
                outcome=str(raw.get("outcome") or ""),
                status="active",
                citations=citations,
                is_demo=doc.is_demo,
            )
            db.add(dec)
            db.flush()

            # Check if this decision supersedes an older decision in the same project
            if mem.status == "superseded" or any(
                kw in mem.content.lower() for kw in ("supersedes", "replaces", "switched from", "deprecated", "changed from")
            ):
                new_vec = mem.embedding or self.embedder.embed_query(mem.content, db=db)
                old_mem_ids = [o.memory_item_id for o in existing_decisions if o.memory_item_id]
                old_mem_map = (
                    {m.id: m.embedding for m in db.query(MemoryItem).filter(MemoryItem.id.in_(old_mem_ids)).all() if m.embedding}
                    if old_mem_ids
                    else {}
                )
                for old in existing_decisions:
                    if old.status != "active":
                        continue
                    old_vec = old_mem_map.get(old.memory_item_id) or self.embedder.embed_query(
                        f"{old.title}. {old.decision_summary}", db=db
                    )
                    if cosine_similarity(new_vec, old_vec) >= 0.36:
                        old.status = "superseded"
                        old.superseded_by_id = dec.id
                        old.change_reason = f"Superseded by decision in '{doc.title}' ({doc.document_date.strftime('%Y-%m-%d')})"

            created.append(dec)

        db.commit()
        return created
