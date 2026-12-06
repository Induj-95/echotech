from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.decision import DecisionRecord
from app.models.user import User
from app.services.authentication_service import AuthenticationService

router = APIRouter(prefix="/decisions", tags=["Decision Intelligence"])


def _serialize_decision(d: DecisionRecord) -> dict:
    return {
        "id": d.id,
        "document_id": d.document_id,
        "title": d.title,
        "decision_summary": d.decision_summary,
        "decision_maker": d.decision_maker,
        "team": d.team,
        "project": d.project,
        "decided_at": d.decided_at.isoformat(),
        "reasoning": d.reasoning,
        "alternatives_considered": d.alternatives_considered or [],
        "supporting_evidence": d.supporting_evidence or [],
        "outcome": d.outcome,
        "status": d.status,
        "superseded_by_id": d.superseded_by_id,
        "change_reason": d.change_reason,
        "citations": d.citations or [],
        "is_demo": d.is_demo,
    }


@router.get("")
def list_decisions(
    project: Optional[str] = None,
    team: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if not accessible_ids:
        return {"items": [], "total": 0}

    q = db.query(DecisionRecord).filter(DecisionRecord.document_id.in_(accessible_ids))
    if project:
        q = q.filter(DecisionRecord.project == project)
    if team:
        q = q.filter(DecisionRecord.team == team)
    if status:
        q = q.filter(DecisionRecord.status == status)
    if search:
        q = q.filter(
            (DecisionRecord.title.ilike(f"%{search}%"))
            | (DecisionRecord.decision_summary.ilike(f"%{search}%"))
            | (DecisionRecord.reasoning.ilike(f"%{search}%"))
        )

    items = q.order_by(DecisionRecord.decided_at.desc()).all()
    return {"items": [_serialize_decision(d) for d in items], "total": len(items)}


@router.get("/{decision_id}")
def get_decision_detail(
    decision_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    d = db.query(DecisionRecord).filter(DecisionRecord.id == decision_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Decision record not found")
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if d.document_id not in accessible_ids:
        raise HTTPException(status_code=403, detail="Access denied")

    superseded_by = None
    if d.superseded_by_id:
        sb = db.query(DecisionRecord).filter(DecisionRecord.id == d.superseded_by_id).first()
        if sb and sb.document_id in accessible_ids:
            superseded_by = _serialize_decision(sb)

    supersedes = [
        _serialize_decision(old)
        for old in db.query(DecisionRecord).filter(DecisionRecord.superseded_by_id == d.id).all()
        if old.document_id in accessible_ids
    ]

    return {
        "decision": _serialize_decision(d),
        "superseded_by": superseded_by,
        "supersedes": supersedes,
    }
