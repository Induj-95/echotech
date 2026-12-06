from __future__ import annotations

import re
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.conflict import KnowledgeConflict
from app.models.document import Document
from app.models.knowledge import MemoryItem
from app.services.embedding_service import EmbeddingService, cosine_similarity
from app.services.llm_provider_service import LLMProviderService


OPPOSITE_PAIRS: List[Tuple[str, str]] = [
    ("require", "forbid"),
    ("required", "optional"),
    ("mandatory", "deprecated"),
    ("enable", "disable"),
    ("enabled", "disabled"),
    ("adopt", "deprecate"),
    ("adopted", "replaced"),
    ("use ", "avoid "),
    ("must use", "do not use"),
    ("synchronous", "asynchronous"),
    ("sync", "async"),
    ("monolith", "microservice"),
    ("offset pagination", "cursor pagination"),
    ("direct connection", "pgbouncer"),
    ("allow", "block"),
]

MUTUAL_EXCLUSIVE_TECHS = [
    ("redis", "memcached"),
    ("kafka", "rabbitmq"),
    ("rest", "graphql"),
    ("offset", "cursor"),
    ("jwt", "session cookie"),
]


class ConflictDetectionService:
    """Detects contradictory decisions, changed requirements, and outdated technical documentation."""

    def __init__(self) -> None:
        self.embedder = EmbeddingService()
        self.llm = LLMProviderService()

    def detect_conflicts_for_document(self, db: Session, new_doc: Document) -> List[KnowledgeConflict]:
        new_memories = db.query(MemoryItem).filter(MemoryItem.document_id == new_doc.id).all()
        if not new_memories:
            return []

        other_memories = (
            db.query(MemoryItem)
            .join(Document, MemoryItem.document_id == Document.id)
            .filter(
                MemoryItem.document_id != new_doc.id,
                Document.status == "completed",
            )
            .all()
        )
        if not other_memories:
            return []

        doc_ids = {m.document_id for m in other_memories}
        other_docs = {d.id: d for d in db.query(Document).filter(Document.id.in_(doc_ids)).all()}

        created: List[KnowledgeConflict] = []
        for nm in new_memories:
            n_vec = nm.embedding or self.embedder.embed_query(f"{nm.title}. {nm.content}", db=db)
            for om in other_memories:
                odoc = other_docs.get(om.document_id)
                if not odoc:
                    continue

                # Focus conflict checks on same project or shared organizational standards
                if odoc.project != new_doc.project and odoc.category != new_doc.category:
                    continue

                o_vec = om.embedding or self.embedder.embed_query(f"{om.title}. {om.content}", db=db)
                sim = cosine_similarity(n_vec, o_vec)
                if sim < 0.30:
                    continue

                conflict_info = self._evaluate_contradiction(nm, new_doc, om, odoc, sim)
                if not conflict_info:
                    continue

                ctype, severity, confidence, desc = conflict_info
                # Avoid duplicate conflicts for the same doc pair and title
                exists = (
                    db.query(KnowledgeConflict)
                    .filter(
                        ((KnowledgeConflict.document_a_id == odoc.id) & (KnowledgeConflict.document_b_id == new_doc.id))
                        | ((KnowledgeConflict.document_a_id == new_doc.id) & (KnowledgeConflict.document_b_id == odoc.id))
                    )
                    .filter(KnowledgeConflict.conflict_type == ctype)
                    .first()
                )
                if exists:
                    continue

                conflict = KnowledgeConflict(
                    conflict_type=ctype,
                    severity=severity,
                    title=f"Conflict between '{odoc.title}' and '{new_doc.title}'",
                    description=desc,
                    statement_a=om.content[:450],
                    source_a={
                        "document_id": odoc.id,
                        "document_title": odoc.title,
                        "project": odoc.project,
                        "team": odoc.team,
                        "page_number": (om.source_ref or {}).get("page_number", 1),
                        "section_title": (om.source_ref or {}).get("section_title", "Main"),
                    },
                    date_a=odoc.document_date,
                    statement_b=nm.content[:450],
                    source_b={
                        "document_id": new_doc.id,
                        "document_title": new_doc.title,
                        "project": new_doc.project,
                        "team": new_doc.team,
                        "page_number": (nm.source_ref or {}).get("page_number", 1),
                        "section_title": (nm.source_ref or {}).get("section_title", "Main"),
                    },
                    date_b=new_doc.document_date,
                    document_a_id=odoc.id,
                    document_b_id=new_doc.id,
                    confidence=round(confidence, 2),
                    status="unresolved",
                    project=new_doc.project,
                    is_demo=new_doc.is_demo,
                )
                db.add(conflict)
                created.append(conflict)

        db.commit()
        return created

    def _evaluate_contradiction(
        self,
        nm: MemoryItem,
        ndoc: Document,
        om: MemoryItem,
        odoc: Document,
        sim: float,
    ) -> Optional[Tuple[str, str, float, str]]:
        a = om.content.lower()
        b = nm.content.lower()

        # 1. Explicit superseding / deprecation language
        if re.search(r"\b(supersedes|replaces|deprecated|reverted|no longer|instead of|changed from)\b", b):
            ctype = "superseded_solution" if "solution" in {nm.memory_type, om.memory_type} else "changed_requirement"
            if "decision" in {nm.memory_type, om.memory_type}:
                ctype = "contradictory_decision"
            return (
                ctype,
                "high",
                min(0.95, 0.65 + sim * 0.3),
                f"'{ndoc.title}' introduces a policy/technical change that supersedes or contradicts earlier guidance in '{odoc.title}'.",
            )

        # 2. Opposite polarity directives on similar topics
        for pos, neg in OPPOSITE_PAIRS:
            if (pos in a and neg in b) or (neg in a and pos in b):
                ctype = "contradictory_decision" if "decision" in {nm.memory_type, om.memory_type} else "conflicting_info"
                return (
                    ctype,
                    "high" if sim > 0.45 else "medium",
                    min(0.92, 0.58 + sim * 0.35),
                    f"Opposing directives detected ('{pos}' vs '{neg}') across '{odoc.title}' and '{ndoc.title}'.",
                )

        # 3. Conflicting numerical specifications (e.g., retention days, timeouts, pool size, SLA ms)
        nums_a = re.findall(r"(\d+)\s*(ms|seconds|sec|s|minutes|min|hours|days|connections|mb|gb|%)", a)
        nums_b = re.findall(r"(\d+)\s*(ms|seconds|sec|s|minutes|min|hours|days|connections|mb|gb|%)", b)
        for val_a, unit_a in nums_a:
            for val_b, unit_b in nums_b:
                if unit_a == unit_b and val_a != val_b and sim >= 0.42:
                    return (
                        "outdated_documentation",
                        "medium",
                        min(0.89, 0.55 + sim * 0.35),
                        f"Conflicting quantitative specification ({val_a} {unit_a} vs {val_b} {unit_b}) between '{odoc.title}' and '{ndoc.title}'.",
                    )

        # 4. Mutually exclusive technology standards in the same project
        for t1, t2 in MUTUAL_EXCLUSIVE_TECHS:
            if ((t1 in a and t2 not in a and t2 in b and t1 not in b) or (t2 in a and t1 not in a and t1 in b and t2 not in b)) and sim >= 0.42:
                return (
                    "contradictory_decision",
                    "medium",
                    min(0.86, 0.55 + sim * 0.3),
                    f"Conflicting technology choices ({t1} vs {t2}) found for {ndoc.project} across '{odoc.title}' and '{ndoc.title}'.",
                )

        return None
