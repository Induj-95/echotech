from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.discovery import ForgottenDiscovery
from app.models.document import Document
from app.models.user import User
from app.services.authentication_service import AuthenticationService
from app.services.discovery_service import DiscoveryService

router = APIRouter(prefix="/discoveries", tags=["Forgotten Knowledge Discovery"])


class DiscoveryStatusUpdate(BaseModel):
    status: str  # new | acknowledged | applied | dismissed


def _serialize_discovery(d: ForgottenDiscovery) -> dict:
    return {
        "id": d.id,
        "trigger_document_id": d.trigger_document_id,
        "historical_document_id": d.historical_document_id,
        "discovery_type": d.discovery_type,
        "title": d.title,
        "summary": d.summary,
        "explanation": d.explanation,
        "recommendation": d.recommendation,
        "semantic_score": d.semantic_score,
        "entity_overlap_score": d.entity_overlap_score,
        "recency_score": d.recency_score,
        "context_score": d.context_score,
        "relevance_score": d.relevance_score,
        "shared_entities": d.shared_entities or [],
        "citations": d.citations or [],
        "status": d.status,
        "project": d.project,
        "team": d.team,
        "is_demo": d.is_demo,
        "created_at": d.created_at.isoformat(),
    }


@router.get("")
def list_discoveries(
    discovery_type: Optional[str] = None,
    status: Optional[str] = None,
    project: Optional[str] = None,
    min_score: float = Query(default=0.0, ge=0.0, le=1.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if not accessible_ids:
        return {"items": [], "total": 0}

    q = db.query(ForgottenDiscovery).filter(
        ForgottenDiscovery.trigger_document_id.in_(accessible_ids),
        ForgottenDiscovery.historical_document_id.in_(accessible_ids),
        ForgottenDiscovery.relevance_score >= min_score,
    )
    if discovery_type:
        q = q.filter(ForgottenDiscovery.discovery_type == discovery_type)
    if status:
        q = q.filter(ForgottenDiscovery.status == status)
    if project:
        q = q.filter(ForgottenDiscovery.project == project)

    items = q.order_by(ForgottenDiscovery.relevance_score.desc(), ForgottenDiscovery.created_at.desc()).all()
    return {"items": [_serialize_discovery(d) for d in items], "total": len(items)}


@router.post("/scan")
def trigger_discovery_scan(
    document_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    svc = DiscoveryService()
    if document_id:
        if document_id not in accessible_ids:
            raise HTTPException(status_code=403, detail="Access denied")
        doc = db.query(Document).filter(Document.id == document_id, Document.status == "completed").first()
        if not doc:
            raise HTTPException(status_code=404, detail="Completed document not found")
        docs = [doc]
    else:
        docs = (
            db.query(Document)
            .filter(Document.id.in_(accessible_ids), Document.status == "completed")
            .order_by(Document.document_date.desc())
            .limit(20)
            .all()
        )

    new_count = 0
    for d in docs:
        found = svc.run_discovery_for_document(db, d)
        new_count += len(found)
    return {"scanned_documents": len(docs), "new_discoveries": new_count}


@router.patch("/{discovery_id}")
def update_discovery_status(
    discovery_id: str,
    payload: DiscoveryStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.status not in {"new", "acknowledged", "applied", "dismissed"}:
        raise HTTPException(status_code=400, detail="Invalid discovery status")
    d = db.query(ForgottenDiscovery).filter(ForgottenDiscovery.id == discovery_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Discovery not found")
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if d.trigger_document_id not in accessible_ids or d.historical_document_id not in accessible_ids:
        raise HTTPException(status_code=403, detail="Access denied")

    d.status = payload.status
    db.commit()
    db.refresh(d)
    return _serialize_discovery(d)
