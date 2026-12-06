from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.cache import get_cache
from app.models.audit import TokenUsageLog
from app.models.conflict import KnowledgeConflict
from app.models.decision import DecisionRecord
from app.models.discovery import ForgottenDiscovery
from app.models.document import Document, DocumentChunk
from app.models.graph import GraphEdge, GraphNode
from app.models.knowledge import MemoryItem
from app.models.user import User
from app.services.authentication_service import AuthenticationService


class AnalyticsService:
    """Computes real organizational memory analytics strictly from live database records."""

    @staticmethod
    def get_overview(db: Session, user: User) -> Dict[str, Any]:
        accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, user))
        docs = db.query(Document).filter(Document.id.in_(accessible_ids)).all() if accessible_ids else []
        completed_docs = [d for d in docs if d.status == "completed"]
        doc_ids = {d.id for d in docs}

        memories = (
            db.query(MemoryItem).filter(MemoryItem.document_id.in_(doc_ids)).all()
            if doc_ids
            else []
        )
        decisions = (
            db.query(DecisionRecord).filter(DecisionRecord.document_id.in_(doc_ids)).all()
            if doc_ids
            else []
        )
        discoveries = (
            db.query(ForgottenDiscovery)
            .filter(ForgottenDiscovery.trigger_document_id.in_(doc_ids))
            .all()
            if doc_ids
            else []
        )
        conflicts = (
            db.query(KnowledgeConflict)
            .filter(
                (KnowledgeConflict.document_a_id.in_(doc_ids))
                | (KnowledgeConflict.document_b_id.in_(doc_ids))
            )
            .all()
            if doc_ids
            else []
        )
        chunks_count = (
            db.query(DocumentChunk).filter(DocumentChunk.document_id.in_(doc_ids)).count()
            if doc_ids
            else 0
        )

        projects = sorted({d.project for d in docs if d.project})
        unresolved_conflicts = [c for c in conflicts if c.status == "unresolved"]

        # Most connected entities via graph edge degree
        nodes = db.query(GraphNode).all()
        edges = db.query(GraphEdge).all()
        degree: Counter[str] = Counter()
        for e in edges:
            if e.evidence_document_id is None or e.evidence_document_id in doc_ids:
                degree[e.source_node_id] += 1
                degree[e.target_node_id] += 1
        node_map = {n.id: n for n in nodes}
        top_entities = []
        for nid, deg in degree.most_common(10):
            node = node_map.get(nid)
            if node and node.node_type != "document":
                top_entities.append({
                    "id": node.id,
                    "name": node.name,
                    "type": node.node_type,
                    "connections": deg,
                    "mentions": node.mention_count,
                })

        # Recurring problems across memory items
        problem_memories = [m for m in memories if m.memory_type == "unresolved_problem"]
        problem_by_tag: Counter[str] = Counter()
        for pm in problem_memories:
            for tag in (pm.tags or [pm.project]):
                if tag and tag not in {pm.project, pm.team}:
                    problem_by_tag[tag] += 1
        recurring_problems = [
            {"topic": k, "count": v} for k, v in problem_by_tag.most_common(8)
        ]

        # Ingestion trend by month/day
        by_date: Counter[str] = Counter()
        for d in docs:
            dt_key = d.document_date.strftime("%Y-%m")
            by_date[dt_key] += 1
        ingestion_trends = [
            {"period": k, "documents": v} for k, v in sorted(by_date.items())
        ]

        # Knowledge distribution by project & type
        proj_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"documents": 0, "problems": 0, "solutions": 0, "decisions": 0})
        for d in docs:
            proj_stats[d.project]["documents"] += 1
        for m in memories:
            if m.memory_type == "unresolved_problem":
                proj_stats[m.project]["problems"] += 1
            elif m.memory_type in {"solution", "lesson_learned"}:
                proj_stats[m.project]["solutions"] += 1
            elif m.memory_type == "decision":
                proj_stats[m.project]["decisions"] += 1

        # Identify real knowledge gaps (projects with problems > solutions or < 2 docs)
        knowledge_gaps = []
        for proj, st in proj_stats.items():
            if st["problems"] > st["solutions"]:
                knowledge_gaps.append({
                    "area": proj,
                    "gap_type": "Unmatched Problems",
                    "severity": "high" if st["problems"] - st["solutions"] >= 2 else "medium",
                    "detail": f"{st['problems']} recorded problem(s) vs {st['solutions']} documented solution/lesson(s).",
                })
            elif st["documents"] <= 1:
                knowledge_gaps.append({
                    "area": proj,
                    "gap_type": "Sparse Documentation",
                    "severity": "low",
                    "detail": f"Only {st['documents']} document indexed for {proj}.",
                })

        # Discovery activity breakdown
        disc_by_type: Counter[str] = Counter(d.discovery_type for d in discoveries)
        discovery_activity = [
            {"type": k.replace("_", " ").title(), "count": v}
            for k, v in disc_by_type.items()
        ]

        # Token & cost optimization metrics
        usage_rows = db.query(TokenUsageLog).all()
        total_in_tok = sum(u.input_tokens for u in usage_rows)
        total_out_tok = sum(u.output_tokens for u in usage_rows)
        total_cost = round(sum(u.estimated_cost_usd for u in usage_rows), 5)
        cache_hits = sum(1 for u in usage_rows if u.cache_hit)
        cache = get_cache()

        return {
            "totals": {
                "documents": len(docs),
                "completed_documents": len(completed_docs),
                "chunks": chunks_count,
                "knowledge_units": len(memories),
                "decisions_extracted": len(decisions),
                "projects_represented": len(projects),
                "discoveries_generated": len(discoveries),
                "unresolved_conflicts": len(unresolved_conflicts),
                "total_conflicts": len(conflicts),
            },
            "most_connected_entities": top_entities[:8],
            "recurring_problems": recurring_problems,
            "ingestion_trends": ingestion_trends,
            "discovery_activity": discovery_activity,
            "project_breakdown": [{"project": p, **st} for p, st in sorted(proj_stats.items())],
            "knowledge_gaps": knowledge_gaps,
            "ai_efficiency": {
                "total_input_tokens": total_in_tok,
                "total_output_tokens": total_out_tok,
                "estimated_cost_usd": total_cost,
                "llm_cache_hits": cache_hits,
                "cache_backend": cache.backend_name,
                "runtime_cache_hits": cache.hits,
                "runtime_cache_misses": cache.misses,
            },
        }
