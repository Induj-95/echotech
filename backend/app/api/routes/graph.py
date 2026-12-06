from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.services.authentication_service import AuthenticationService
from app.services.knowledge_graph_service import KnowledgeGraphService

router = APIRouter(prefix="/graph", tags=["Knowledge Graph"])


@router.get("")
def get_knowledge_graph(
    search: Optional[str] = None,
    node_type: Optional[str] = None,
    center_node_id: Optional[str] = None,
    limit: int = Query(default=90, ge=10, le=250),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    svc = KnowledgeGraphService()
    nodes, edges = svc.query_subgraph(
        db=db,
        search=search,
        node_type=node_type,
        center_node_id=center_node_id,
        accessible_doc_ids=accessible_ids,
        limit=limit,
    )
    return {
        "nodes": [
            {
                "id": n.id,
                "node_type": n.node_type,
                "name": n.name,
                "description": n.description,
                "project": n.project,
                "team": n.team,
                "mention_count": n.mention_count,
                "properties": n.properties or {},
            }
            for n in nodes
        ],
        "edges": [
            {
                "id": e.id,
                "source": e.source_node_id,
                "target": e.target_node_id,
                "relation_type": e.relation_type,
                "weight": e.weight,
                "evidence_document_id": e.evidence_document_id,
                "evidence_excerpt": e.evidence_excerpt,
            }
            for e in edges
        ],
    }
