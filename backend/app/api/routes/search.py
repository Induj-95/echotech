from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.knowledge import ChatMessage, ChatSession
from app.models.user import User
from app.services.retrieval_service import RetrievalService

router = APIRouter(prefix="/search", tags=["Intelligent Retrieval"])


class SearchFilters(BaseModel):
    project: Optional[str] = None
    team: Optional[str] = None
    person: Optional[str] = None
    source_type: Optional[str] = None
    category: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None


class AskRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    session_id: Optional[str] = None
    filters: SearchFilters = Field(default_factory=SearchFilters)


@router.post("/query")
def hybrid_search_only(
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = RetrievalService()
    f = payload.filters
    results = svc.hybrid_search(
        db=db,
        user=current_user,
        query=payload.query,
        project=f.project,
        team=f.team,
        person=f.person,
        source_type=f.source_type,
        category=f.category,
        date_from=svc._parse_iso(f.date_from),
        date_to=svc._parse_iso(f.date_to),
    )
    return {"query": payload.query, "results": results}


@router.post("/ask")
def ask_assistant(
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = RetrievalService()
    return svc.answer_query(
        db=db,
        user=current_user,
        query=payload.query,
        session_id=payload.session_id,
        filters=payload.filters.model_dump(exclude_none=True),
    )


@router.post("/ask/stream")
def ask_assistant_stream(
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = RetrievalService()
    result = svc.answer_query(
        db=db,
        user=current_user,
        query=payload.query,
        session_id=payload.session_id,
        filters=payload.filters.model_dump(exclude_none=True),
    )

    def _event_stream():
        # Stream metadata & citations first, then token chunks of the verified answer
        yield f"event: meta\ndata: {json.dumps({'session_id': result['session_id'], 'citations': result['citations'], 'follow_up_questions': result['follow_up_questions'], 'confidence': result['confidence'], 'groundedness_score': result.get('groundedness_score', 0.0), 'latency_ms': result.get('latency_ms', 0), 'insufficient_evidence': result['insufficient_evidence']})}\n\n"
        words = result["answer"].split(" ")
        chunk_size = 6
        for i in range(0, len(words), chunk_size):
            piece = " ".join(words[i : i + chunk_size]) + (" " if i + chunk_size < len(words) else "")
            yield f"event: token\ndata: {json.dumps({'text': piece})}\n\n"
        yield f"event: done\ndata: {json.dumps({'message_id': result['message_id']})}\n\n"

    return StreamingResponse(_event_stream(), media_type="text/event-stream")


@router.get("/sessions")
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .limit(30)
        .all()
    )
    return {
        "items": [
            {
                "id": s.id,
                "title": s.title,
                "filters": s.filters_json,
                "created_at": s.created_at.isoformat(),
                "updated_at": s.updated_at.isoformat(),
            }
            for s in sessions
        ]
    }


@router.get("/sessions/{session_id}")
def get_session_messages(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "session": {"id": session.id, "title": session.title, "filters": session.filters_json},
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "citations": m.citations_json or [],
                "follow_up_questions": m.follow_ups_json or [],
                "confidence": m.confidence,
                "insufficient_evidence": m.insufficient_evidence,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }
