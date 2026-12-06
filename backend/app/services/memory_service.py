from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.knowledge import MemoryItem, MemoryRevision
from app.services.embedding_service import EmbeddingService, cosine_similarity


class MemoryService:
    """Persistent organizational memory engine that extends existing memory rather than isolating records."""

    def __init__(self) -> None:
        self.embedder = EmbeddingService()

    def upsert_memories(
        self,
        db: Session,
        doc: Document,
        extracted_memories: List[Dict[str, Any]],
    ) -> List[MemoryItem]:
        if not extracted_memories:
            return []

        texts = [f"{m.get('title', '')}. {m.get('content', '')}" for m in extracted_memories]
        vectors = self.embedder.embed_texts(texts, db=db, document_id=doc.id)

        # Load existing active memories in same project or same type for incremental extension
        existing_memories = (
            db.query(MemoryItem)
            .filter(MemoryItem.document_id != doc.id)
            .order_by(MemoryItem.updated_at.desc())
            .limit(200)
            .all()
        )

        created_or_updated: List[MemoryItem] = []
        for item, vec in zip(extracted_memories, vectors):
            mtype = str(item.get("memory_type") or "historical_fact")
            title = str(item.get("title") or doc.title)[:500]
            content = str(item.get("content") or "").strip()
            if not content:
                continue

            source_ref = {
                "document_id": doc.id,
                "document_title": doc.title,
                "page_number": int(item.get("page_number") or 1),
                "section_title": str(item.get("section") or "Main"),
                "quote": str(item.get("quote") or content[:240]),
            }

            # Check if this extends/updates an existing memory item in the same project & memory_type
            parent_match: Optional[MemoryItem] = None
            best_sim = 0.0
            for ex in existing_memories:
                if ex.project == doc.project and ex.memory_type == mtype and ex.embedding:
                    sim = cosine_similarity(vec, ex.embedding)
                    if sim > 0.78 and sim > best_sim:
                        best_sim = sim
                        parent_match = ex

            if parent_match and best_sim >= 0.88:
                # Extend existing memory record with a revision rather than duplicating
                prev_content = parent_match.content
                if content not in prev_content:
                    parent_match.version += 1
                    parent_match.content = f"{prev_content}\n[Update from {doc.title}]: {content}"
                    parent_match.updated_at = datetime.now(timezone.utc)
                    parent_match.embedding = self.embedder.embed_query(
                        f"{parent_match.title}. {parent_match.content}", db=db
                    )
                    db.add(
                        MemoryRevision(
                            memory_item_id=parent_match.id,
                            version=parent_match.version,
                            previous_content=prev_content,
                            new_content=parent_match.content,
                            change_reason=f"Extended by document '{doc.title}'",
                            source_document_id=doc.id,
                        )
                    )
                created_or_updated.append(parent_match)
            else:
                mem = MemoryItem(
                    document_id=doc.id,
                    chunk_id=item.get("chunk_id"),
                    memory_type=mtype,
                    title=title,
                    content=content,
                    reasoning=str(item.get("reasoning") or ""),
                    project=doc.project,
                    team=doc.team,
                    category=doc.category,
                    author=doc.author,
                    occurred_at=doc.document_date,
                    source_ref=source_ref,
                    tags=doc.tags or [],
                    status=str(item.get("status") or "active"),
                    importance_score=0.85 if mtype in {"decision", "solution", "unresolved_problem"} else 0.65,
                    parent_memory_id=parent_match.id if parent_match else None,
                    version=1,
                    embedding=vec,
                    is_demo=doc.is_demo,
                )
                db.add(mem)
                db.flush()
                created_or_updated.append(mem)

        db.commit()
        return created_or_updated
