from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.knowledge import MemoryItem, MemoryRevision
from app.models.user import User
from app.services.authentication_service import AuthenticationService

router = APIRouter(prefix="/memory", tags=["Organizational Memory"])


@router.get("")
def list_memory_items(
    memory_type: Optional[str] = None,
    project: Optional[str] = None,
    team: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if not accessible_ids:
        return {"items": [], "total": 0}

    q = db.query(MemoryItem).filter(MemoryItem.document_id.in_(accessible_ids))
    if memory_type:
        q = q.filter(MemoryItem.memory_type == memory_type)
    if project:
        q = q.filter(MemoryItem.project == project)
    if team:
        q = q.filter(MemoryItem.team == team)
    if status:
        q = q.filter(MemoryItem.status == status)
    if search:
        q = q.filter((MemoryItem.title.ilike(f"%{search}%")) | (MemoryItem.content.ilike(f"%{search}%")))

    total = q.count()
    items = q.order_by(MemoryItem.occurred_at.desc()).limit(limit).all()
    item_ids = [m.id for m in items]
    revisions = (
        db.query(MemoryRevision)
        .filter(MemoryRevision.memory_item_id.in_(item_ids))
        .order_by(MemoryRevision.version.desc())
        .all()
        if item_ids
        else []
    )
    rev_map = {}
    for r in revisions:
        rev_map.setdefault(r.memory_item_id, []).append({
            "version": r.version,
            "change_reason": r.change_reason,
            "created_at": r.created_at.isoformat(),
        })

    return {
        "total": total,
        "items": [
            {
                "id": m.id,
                "document_id": m.document_id,
                "memory_type": m.memory_type,
                "title": m.title,
                "content": m.content,
                "reasoning": m.reasoning,
                "project": m.project,
                "team": m.team,
                "author": m.author,
                "occurred_at": m.occurred_at.isoformat(),
                "source_ref": m.source_ref,
                "tags": m.tags or [],
                "status": m.status,
                "importance_score": m.importance_score,
                "version": m.version,
                "parent_memory_id": m.parent_memory_id,
                "revisions": rev_map.get(m.id, []),
            }
            for m in items
        ],
    }
