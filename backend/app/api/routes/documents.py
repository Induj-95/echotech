from __future__ import annotations

from datetime import datetime
import ipaddress
import re
from typing import List, Optional
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.document import Document, DocumentChunk, DocumentVersion
from app.models.knowledge import MemoryItem
from app.models.user import User
from app.services.authentication_service import AuthenticationService
from app.services.document_ingestion_service import DocumentIngestionService
from app.workers.task_runner import enqueue_document_processing

router = APIRouter(prefix="/documents", tags=["Documents"])


class DirectTextIngestRequest(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    content: str = Field(min_length=15)
    source_type: str = Field(default="direct_text")  # direct_text | transcript | markdown
    project: str = Field(default="General")
    team: str = Field(default="Engineering")
    category: str = Field(default="Technical")
    author: str = Field(default="")
    document_date: Optional[str] = None
    access_level: str = Field(default="public_org")
    allowed_teams: List[str] = Field(default_factory=list)
    allowed_projects: List[str] = Field(default_factory=list)
    change_note: str = Field(default="Initial ingestion")
    existing_document_id: Optional[str] = None
    process_async: bool = False


class SyncUrlIngestRequest(BaseModel):
    url: str = Field(min_length=8, max_length=1000)
    title: Optional[str] = None
    project: str = Field(default="General")
    team: str = Field(default="Engineering")
    category: str = Field(default="Realtime Feed")
    author: str = Field(default="")
    access_level: str = Field(default="public_org")


class WebhookIngestRequest(BaseModel):
    source: str = Field(default="slack")  # slack | email | meeting | github
    sender: str = Field(min_length=2, max_length=120)
    channel: str = Field(default="general")
    subject: str = Field(min_length=2, max_length=300)
    body: str = Field(min_length=15)
    project: str = Field(default="General")
    team: str = Field(default="Engineering")


def _serialize_doc(doc: Document) -> dict:
    return {
        "id": doc.id,
        "title": doc.title,
        "source_type": doc.source_type,
        "project": doc.project,
        "team": doc.team,
        "category": doc.category,
        "author": doc.author,
        "document_date": doc.document_date.isoformat(),
        "summary": doc.summary,
        "tags": doc.tags or [],
        "access_level": doc.access_level,
        "allowed_teams": doc.allowed_teams or [],
        "allowed_projects": doc.allowed_projects or [],
        "current_version": doc.current_version,
        "status": doc.status,
        "error_message": doc.error_message,
        "is_demo": doc.is_demo,
        "created_at": doc.created_at.isoformat(),
        "updated_at": doc.updated_at.isoformat(),
    }


@router.get("")
def list_documents(
    project: Optional[str] = None,
    team: Optional[str] = None,
    source_type: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible_ids = set(AuthenticationService.filter_accessible_doc_ids(db, current_user))
    if not accessible_ids:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}

    q = db.query(Document).filter(Document.id.in_(accessible_ids))
    if project:
        q = q.filter(Document.project == project)
    if team:
        q = q.filter(Document.team == team)
    if source_type:
        q = q.filter(Document.source_type == source_type)
    if status_filter:
        q = q.filter(Document.status == status_filter)
    if search:
        q = q.filter((Document.title.ilike(f"%{search}%")) | (Document.summary.ilike(f"%{search}%")))

    total = q.count()
    items = (
        q.order_by(Document.document_date.desc(), Document.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [_serialize_doc(d) for d in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/ingest-text")
def ingest_direct_text(
    payload: DirectTextIngestRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = DocumentIngestionService()
    doc_dt = None
    if payload.document_date:
        try:
            doc_dt = datetime.fromisoformat(payload.document_date.replace("Z", "+00:00"))
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid ISO date format for document_date")

    try:
        doc, is_dup = svc.create_or_version_document(
            db=db,
            user=current_user,
            title=payload.title,
            filename=f"{payload.title[:40].replace(' ', '_')}.txt",
            raw_bytes=payload.content.encode("utf-8"),
            source_type=payload.source_type,
            project=payload.project,
            team=payload.team,
            category=payload.category,
            author=payload.author or current_user.full_name,
            document_date=doc_dt,
            access_level=payload.access_level,
            allowed_teams=payload.allowed_teams,
            allowed_projects=payload.allowed_projects,
            change_note=payload.change_note,
            existing_document_id=payload.existing_document_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if is_dup and doc.status == "completed":
        return {"document": _serialize_doc(doc), "duplicate_detected": True}

    if payload.process_async:
        enqueue_document_processing(background_tasks, doc.id)
    else:
        doc = svc.process_document_sync(doc.id, db=db)

    AuthenticationService.log_audit(db, current_user.id, "document.ingest", "document", doc.id)
    return {"document": _serialize_doc(doc), "duplicate_detected": False}


def _validate_public_http_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only valid http/https URLs are supported")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or host.endswith(".local"):
        raise HTTPException(status_code=400, detail="Local or internal network URLs are blocked")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            raise HTTPException(status_code=400, detail="Private IP addresses are blocked")
    except ValueError:
        pass
    return raw_url.strip()


@router.post("/sync-url")
def sync_realtime_url(
    payload: SyncUrlIngestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch real-time external documentation, markdown, JSON, or RSS feeds over HTTP and ingest."""
    url = _validate_public_http_url(payload.url)
    try:
        resp = httpx.get(url, timeout=15.0, follow_redirects=True)
        resp.raise_for_status()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch live URL: {exc}")

    ctype = (resp.headers.get("content-type") or "").lower()
    raw_text = resp.text.strip()
    if "html" in ctype or raw_text.lower().startswith("<!doctype") or "<html" in raw_text[:200].lower():
        raw_text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_text, flags=re.DOTALL | re.IGNORECASE)
        raw_text = re.sub(r"<[^>]+>", " ", raw_text)
        raw_text = re.sub(r"\s+", " ", raw_text).strip()

    if len(raw_text) < 20:
        raise HTTPException(status_code=400, detail="Fetched URL contained insufficient readable text")

    derived_title = (payload.title or urlparse(url).path.strip("/").split("/")[-1] or urlparse(url).hostname or "Live Sync")[:250]
    svc = DocumentIngestionService()
    doc, is_dup = svc.create_or_version_document(
        db=db,
        user=current_user,
        title=derived_title,
        filename=f"{derived_title[:35].replace(' ', '_')}.md",
        raw_bytes=f"Source URL: {url}\n\n{raw_text[:60000]}".encode("utf-8"),
        source_type="markdown",
        project=payload.project,
        team=payload.team,
        category=payload.category,
        author=payload.author or current_user.full_name,
        access_level=payload.access_level,
        change_note=f"Live URL sync from {url}",
    )
    if not (is_dup and doc.status == "completed"):
        doc = svc.process_document_sync(doc.id, db=db)
    AuthenticationService.log_audit(db, current_user.id, "document.sync_url", "document", doc.id, {"url": url})
    return {"document": _serialize_doc(doc), "duplicate_detected": is_dup}


@router.post("/webhook")
def ingest_realtime_webhook(
    payload: WebhookIngestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ingest real-time Slack, email, meeting, or GitHub webhook messages into organizational memory."""
    formatted = (
        f"Source: {payload.source} (#{payload.channel})\n"
        f"Sender: {payload.sender}\n"
        f"Subject: {payload.subject}\n\n"
        f"{payload.body}"
    )
    svc = DocumentIngestionService()
    doc, is_dup = svc.create_or_version_document(
        db=db,
        user=current_user,
        title=f"[{payload.source.upper()}] {payload.subject}",
        filename=f"{payload.source}_{payload.channel}.txt",
        raw_bytes=formatted.encode("utf-8"),
        source_type="transcript" if payload.source == "meeting" else "direct_text",
        project=payload.project,
        team=payload.team,
        category=f"Live {payload.source.title()}",
        author=payload.sender,
        change_note=f"Realtime {payload.source} webhook",
    )
    if not (is_dup and doc.status == "completed"):
        doc = svc.process_document_sync(doc.id, db=db)
    return {"document": _serialize_doc(doc), "duplicate_detected": is_dup}


@router.post("/upload")
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    project: str = Form("General"),
    team: str = Form("Engineering"),
    category: str = Form("Technical"),
    author: str = Form(""),
    source_type: str = Form("auto"),
    access_level: str = Form("public_org"),
    change_note: str = Form("Uploaded via Knowledge Vault"),
    process_async: bool = Form(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = DocumentIngestionService()
    results = []

    for upload in files:
        data = await upload.read()
        fname = upload.filename or "document.txt"
        ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else "txt"
        resolved_type = source_type if source_type != "auto" else (
            "markdown" if ext in {"md", "markdown"} else ext if ext in {"pdf", "docx", "txt", "csv"} else "txt"
        )
        title = fname.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").strip() or fname

        try:
            doc, is_dup = svc.create_or_version_document(
                db=db,
                user=current_user,
                title=title,
                filename=fname,
                raw_bytes=data,
                source_type=resolved_type,
                project=project,
                team=team,
                category=category,
                author=author or current_user.full_name,
                access_level=access_level,
                change_note=change_note,
            )
            if not (is_dup and doc.status == "completed"):
                if process_async:
                    enqueue_document_processing(background_tasks, doc.id)
                else:
                    doc = svc.process_document_sync(doc.id, db=db)
            results.append({
                "filename": fname,
                "document": _serialize_doc(doc),
                "duplicate_detected": is_dup,
                "error": None,
            })
        except Exception as exc:
            results.append({
                "filename": fname,
                "document": None,
                "duplicate_detected": False,
                "error": str(exc),
            })

    return {"uploaded": results}


@router.get("/{document_id}")
def get_document_detail(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not AuthenticationService.user_can_access_document(current_user, doc):
        raise HTTPException(status_code=403, detail="Access denied for this project/team document")

    versions = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.document_id == doc.id)
        .order_by(DocumentVersion.version_number.desc())
        .all()
    )
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id, DocumentChunk.version_number == doc.current_version)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    memories = db.query(MemoryItem).filter(MemoryItem.document_id == doc.id).all()

    return {
        "document": _serialize_doc(doc),
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "filename": v.filename,
                "word_count": v.word_count,
                "page_count": v.page_count,
                "change_note": v.change_note,
                "raw_text": v.raw_text,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
        "chunks": [
            {
                "id": c.id,
                "chunk_index": c.chunk_index,
                "page_number": c.page_number,
                "section_title": c.section_title,
                "content": c.content,
                "token_count": c.token_count,
            }
            for c in chunks
        ],
        "extracted_memories": [
            {
                "id": m.id,
                "memory_type": m.memory_type,
                "title": m.title,
                "content": m.content,
                "reasoning": m.reasoning,
                "status": m.status,
                "source_ref": m.source_ref,
            }
            for m in memories
        ],
    }


@router.post("/{document_id}/retry")
def retry_document_processing(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not AuthenticationService.user_can_access_document(current_user, doc):
        raise HTTPException(status_code=403, detail="Access denied")
    svc = DocumentIngestionService()
    doc = svc.process_document_sync(doc.id, db=db)
    return {"document": _serialize_doc(doc)}


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if current_user.role != "admin" and doc.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Only admins or the document owner can delete documents")
    db.delete(doc)
    db.commit()
    return {"deleted": True, "id": document_id}
