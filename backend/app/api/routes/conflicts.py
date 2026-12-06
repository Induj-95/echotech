from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.conflict import KnowledgeConflict
from app.models.user import User
from app.services.authentication_service import AuthenticationService

router = APIRouter(prefix="/conflicts", tags=["Conflict Monitor"])


class ResolveConflictRequest(BaseModel):
    status: str  # resolved | dismissed | unresolved
    resolution_note: str = ""


def _serialize_conflict(c: KnowledgeConflict) -> dict:
    return {
        "id": c.id,
        "conflict_type": c.conflict_type,
        "severity": c.severity,
        "title": c.title,
        "description": c.description,
        "statement_a": c.statement_a,
        "source_a": c.source_a,
        "date_a": c.date_a.isoformat() if c.date_a else None,
        "statement_b": c.statement_b,
        "source_b": c.source_b,
        "date_b": c.date_b.isoformat() if c.date_b else None,
        "confidence": c.confidence,
        "status": c.status,
        "resolution_note": c.resolution_note,
        "resolved_by": c.resolved_by,
        "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
        "project": c.project,
        "is_demo": c.is_demo,
        "created_at": c.created_at.isoformat(),
    }


@router.get("")
def list_conflicts(
    status: Optional[str] = None,
    severity: Optional[str] = None,
    project: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if not accessible_ids:
        return {"items": [], "total": 0}

    q = db.query(KnowledgeConflict).filter(
        KnowledgeConflict.document_a_id.in_(accessible_ids),
        KnowledgeConflict.document_b_id.in_(accessible_ids),
    )
    if status:
        q = q.filter(KnowledgeConflict.status == status)
    if severity:
        q = q.filter(KnowledgeConflict.severity == severity)
    if project:
        q = q.filter(KnowledgeConflict.project == project)

    items = q.order_by(KnowledgeConflict.confidence.desc(), KnowledgeConflict.created_at.desc()).all()
    return {"items": [_serialize_conflict(c) for c in items], "total": len(items)}


@router.patch("/{conflict_id}")
def resolve_conflict(
    conflict_id: str,
    payload: ResolveConflictRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.status not in {"resolved", "dismissed", "unresolved"}:
        raise HTTPException(status_code=400, detail="Invalid conflict status")
    c = db.query(KnowledgeConflict).filter(KnowledgeConflict.id == conflict_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Conflict not found")

    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if (c.document_a_id and c.document_a_id not in accessible_ids) or (
        c.document_b_id and c.document_b_id not in accessible_ids
    ):
        raise HTTPException(status_code=403, detail="Access denied")

    c.status = payload.status
    c.resolution_note = payload.resolution_note
    if payload.status in {"resolved", "dismissed"}:
        c.resolved_by = current_user.full_name
        c.resolved_at = datetime.now(timezone.utc)
    else:
        c.resolved_by = None
        c.resolved_at = None
    db.commit()
    db.refresh(c)
    return _serialize_conflict(c)
