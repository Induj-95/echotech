from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.storage import compute_sha256, get_storage_backend
from app.models.document import Document, DocumentChunk, DocumentVersion
from app.models.user import User
from app.services.conflict_detection_service import ConflictDetectionService
from app.services.decision_intelligence_service import DecisionIntelligenceService
from app.services.discovery_service import DiscoveryService
from app.services.embedding_service import EmbeddingService
from app.services.extraction_service import ExtractionService
from app.services.knowledge_graph_service import KnowledgeGraphService
from app.services.llm_provider_service import estimate_tokens
from app.services.memory_service import MemoryService
from app.services.notification_service import NotificationService

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv", ".md", ".markdown", ".log"}


class DocumentIngestionService:
    """Handles validation, multi-format parsing, versioning, deduplication, chunking, and pipeline orchestration."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.storage = get_storage_backend()
        self.embedder = EmbeddingService()
        self.extractor = ExtractionService()
        self.memory_service = MemoryService()
        self.graph_service = KnowledgeGraphService()
        self.discovery_service = DiscoveryService()
        self.conflict_service = ConflictDetectionService()
        self.decision_service = DecisionIntelligenceService()
        self.notification_service = NotificationService()

    def extract_text_pages(self, filename: str, data: bytes, source_type: str) -> List[Tuple[int, str]]:
        """Parse uploaded bytes into [(page_number, text)] preserving structure."""
        if len(data) == 0:
            raise ValueError("Uploaded content is empty")
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError("File exceeds maximum allowed size (25 MB)")

        ext = Path(filename).suffix.lower()
        if ext and ext not in SUPPORTED_EXTENSIONS and source_type not in {"transcript", "direct_text"}:
            raise ValueError(f"Unsupported file format '{ext}'. Supported: PDF, DOCX, TXT, CSV, Markdown")

        if ext == ".pdf" or source_type == "pdf":
            reader = PdfReader(io.BytesIO(data))
            pages: List[Tuple[int, str]] = []
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    pages.append((idx, txt))
            if not pages:
                raise ValueError("PDF contained no extractable text")
            return pages

        if ext == ".docx" or source_type == "docx":
            doc = DocxDocument(io.BytesIO(data))
            blocks: List[str] = []
            for p in doc.paragraphs:
                if p.text.strip():
                    style = getattr(p.style, "name", "") or ""
                    if "Heading" in style:
                        blocks.append(f"## {p.text.strip()}")
                    else:
                        blocks.append(p.text.strip())
            for tbl in doc.tables:
                for row in tbl.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        blocks.append(" | ".join(cells))
            full_text = "\n\n".join(blocks).strip()
            if not full_text:
                raise ValueError("DOCX contained no extractable text")
            return [(1, full_text)]

        decoded = data.decode("utf-8", errors="replace").strip()
        if not decoded:
            raise ValueError("Document contains no readable text")

        if ext == ".csv" or source_type == "csv":
            reader = csv.DictReader(io.StringIO(decoded))
            rows_text: List[str] = []
            for i, row in enumerate(reader, start=1):
                pairs = [f"{k}: {v}" for k, v in row.items() if k and v]
                if pairs:
                    rows_text.append(f"Record {i} — " + "; ".join(pairs))
            if not rows_text:
                return [(1, decoded)]
            return [(1, "\n".join(rows_text))]

        return [(1, decoded)]

    def adaptive_chunk_pages(self, pages: List[Tuple[int, str]]) -> List[Dict[str, Any]]:
        """Split pages into section-aware overlapping chunks."""
        max_c = self.settings.chunk_max_chars
        overlap = self.settings.chunk_overlap_chars
        chunks: List[Dict[str, Any]] = []
        chunk_idx = 0

        for page_num, page_text in pages:
            # Split by markdown headings or double newlines
            lines = page_text.splitlines()
            current_section = "Overview"
            sections: List[Tuple[str, str]] = []
            buf: List[str] = []

            for ln in lines:
                heading_m = re.match(r"^#{1,4}\s+(.+)$", ln.strip())
                label_m = re.match(r"^([A-Z][A-Za-z0-9 /&_-]{2,45}):\s*$", ln.strip())
                if heading_m or label_m:
                    if buf:
                        sections.append((current_section, "\n".join(buf).strip()))
                        buf = []
                    current_section = (heading_m.group(1) if heading_m else label_m.group(1)).strip()
                else:
                    buf.append(ln)
            if buf:
                sections.append((current_section, "\n".join(buf).strip()))

            for sec_title, sec_body in sections:
                if not sec_body:
                    continue
                if len(sec_body) <= max_c:
                    chunks.append({
                        "chunk_index": chunk_idx,
                        "page_number": page_num,
                        "section_title": sec_title[:500],
                        "char_start": 0,
                        "char_end": len(sec_body),
                        "content": sec_body,
                    })
                    chunk_idx += 1
                else:
                    start = 0
                    while start < len(sec_body):
                        end = min(len(sec_body), start + max_c)
                        if end < len(sec_body):
                            # Prefer breaking at sentence/newline boundary
                            snap = sec_body.rfind("\n", start + int(max_c * 0.55), end)
                            if snap == -1:
                                snap = sec_body.rfind(". ", start + int(max_c * 0.55), end)
                                if snap != -1:
                                    snap += 1
                            if snap != -1:
                                end = snap
                        piece = sec_body[start:end].strip()
                        if piece:
                            chunks.append({
                                "chunk_index": chunk_idx,
                                "page_number": page_num,
                                "section_title": sec_title[:500],
                                "char_start": start,
                                "char_end": end,
                                "content": piece,
                            })
                            chunk_idx += 1
                        if end >= len(sec_body):
                            break
                        start = max(start + 1, end - overlap)
        return chunks

    def create_or_version_document(
        self,
        db: Session,
        user: Optional[User],
        title: str,
        filename: str,
        raw_bytes: bytes,
        source_type: str,
        project: str = "General",
        team: str = "Engineering",
        category: str = "Technical",
        author: str = "Unknown",
        document_date: Optional[datetime] = None,
        access_level: str = "public_org",
        allowed_teams: Optional[List[str]] = None,
        allowed_projects: Optional[List[str]] = None,
        change_note: str = "Initial ingestion",
        existing_document_id: Optional[str] = None,
        is_demo: bool = False,
    ) -> Tuple[Document, bool]:
        """Validate, store raw artifact, detect duplicates or create a new version.

        Returns (document, is_exact_duplicate).
        """
        pages = self.extract_text_pages(filename, raw_bytes, source_type)
        raw_text = "\n\n".join(txt for _p, txt in pages)
        content_hash = compute_sha256(raw_text.encode("utf-8"))

        # Check exact duplicate across same title & project or explicit target
        target_doc: Optional[Document] = None
        if existing_document_id:
            target_doc = db.query(Document).filter(Document.id == existing_document_id).first()
        if target_doc is None:
            target_doc = (
                db.query(Document)
                .filter(Document.title == title.strip(), Document.project == project.strip())
                .first()
            )

        if target_doc and target_doc.content_hash == content_hash:
            return target_doc, True

        # Check identical content hash under another title if not explicitly versioning
        if target_doc is None:
            hash_dup = db.query(Document).filter(Document.content_hash == content_hash).first()
            if hash_dup:
                return hash_dup, True

        doc_dt = document_date or datetime.now(timezone.utc)
        if doc_dt.tzinfo is None:
            doc_dt = doc_dt.replace(tzinfo=timezone.utc)

        if target_doc is not None:
            # New version of existing document
            new_ver_num = target_doc.current_version + 1
            storage_key = f"docs/{target_doc.id}/v{new_ver_num}_{Path(filename).name}"
            storage_uri = self.storage.save_bytes(storage_key, raw_bytes)

            target_doc.current_version = new_ver_num
            target_doc.content_hash = content_hash
            target_doc.status = "queued"
            target_doc.error_message = None
            target_doc.updated_at = datetime.now(timezone.utc)
            if document_date:
                target_doc.document_date = doc_dt

            ver = DocumentVersion(
                document_id=target_doc.id,
                version_number=new_ver_num,
                filename=filename,
                storage_uri=storage_uri,
                content_hash=content_hash,
                raw_text=raw_text,
                word_count=len(raw_text.split()),
                page_count=len(pages),
                change_note=change_note or f"Updated to version {new_ver_num}",
                uploaded_by=user.id if user else None,
            )
            db.add(ver)
            db.commit()
            db.refresh(target_doc)
            return target_doc, False

        doc = Document(
            title=title.strip(),
            source_type=source_type,
            project=project.strip() or "General",
            team=team.strip() or "Engineering",
            category=category.strip() or "Technical",
            author=author.strip() or (user.full_name if user else "Unknown"),
            document_date=doc_dt,
            access_level=access_level,
            allowed_teams=allowed_teams or ([team] if access_level == "team" else []),
            allowed_projects=allowed_projects or ([project] if access_level == "project" else []),
            current_version=1,
            status="queued",
            content_hash=content_hash,
            is_demo=is_demo,
            created_by=user.id if user else None,
        )
        db.add(doc)
        db.flush()

        storage_key = f"docs/{doc.id}/v1_{Path(filename).name}"
        storage_uri = self.storage.save_bytes(storage_key, raw_bytes)

        ver = DocumentVersion(
            document_id=doc.id,
            version_number=1,
            filename=filename,
            storage_uri=storage_uri,
            content_hash=content_hash,
            raw_text=raw_text,
            word_count=len(raw_text.split()),
            page_count=len(pages),
            change_note=change_note,
            uploaded_by=user.id if user else None,
        )
        db.add(ver)
        db.commit()
        db.refresh(doc)
        return doc, False

    def process_document_sync(self, document_id: str, db: Optional[Session] = None) -> Document:
        """Execute full idempotent ingestion, extraction, embedding, memory, graph, discovery & conflict pipeline."""
        owns_db = db is None
        session = db or SessionLocal()
        try:
            doc = session.query(Document).filter(Document.id == document_id).first()
            if not doc:
                raise ValueError(f"Document {document_id} not found")

            doc.status = "processing"
            doc.error_message = None
            session.commit()

            latest_ver = (
                session.query(DocumentVersion)
                .filter(
                    DocumentVersion.document_id == doc.id,
                    DocumentVersion.version_number == doc.current_version,
                )
                .first()
            )
            if not latest_ver:
                raise ValueError("Latest document version missing")

            # Reconstruct pages from raw_text or storage if PDF
            pages: List[Tuple[int, str]]
            if doc.source_type == "pdf" and latest_ver.storage_uri.startswith("local://"):
                key = latest_ver.storage_uri.replace("local://", "", 1)
                if self.storage.exists(key):
                    pages = self.extract_text_pages(latest_ver.filename, self.storage.read_bytes(key), "pdf")
                else:
                    pages = [(1, latest_ver.raw_text)]
            else:
                pages = [(1, latest_ver.raw_text)]

            chunk_dicts = self.adaptive_chunk_pages(pages)
            _, emb_model = self.embedder.active_provider_and_model()

            # Deduplicate embeddings for unchanged chunk hashes
            chunk_hashes = [compute_sha256(c["content"].encode("utf-8")) for c in chunk_dicts]
            existing_hash_map: Dict[str, List[float]] = {}
            if chunk_hashes:
                prev_chunks = (
                    session.query(DocumentChunk)
                    .filter(DocumentChunk.content_hash.in_(chunk_hashes))
                    .all()
                )
                for pc in prev_chunks:
                    if pc.embedding and pc.embedding_model == emb_model:
                        existing_hash_map[pc.content_hash] = pc.embedding

            to_embed_indices: List[int] = []
            to_embed_texts: List[str] = []
            for idx, (cd, chash) in enumerate(zip(chunk_dicts, chunk_hashes)):
                if chash not in existing_hash_map:
                    to_embed_indices.append(idx)
                    to_embed_texts.append(f"{doc.title} | {cd['section_title']}\n{cd['content']}")

            new_vectors = (
                self.embedder.embed_texts(to_embed_texts, db=session, document_id=doc.id)
                if to_embed_texts
                else []
            )
            vec_by_idx = dict(zip(to_embed_indices, new_vectors))

            # Clear any partial chunks for this exact version (idempotent retry)
            session.query(DocumentChunk).filter(
                DocumentChunk.document_id == doc.id,
                DocumentChunk.version_number == doc.current_version,
            ).delete()

            saved_chunks: List[Dict[str, Any]] = []
            for idx, (cd, chash) in enumerate(zip(chunk_dicts, chunk_hashes)):
                vec = existing_hash_map.get(chash) or vec_by_idx.get(idx)
                chunk_row = DocumentChunk(
                    document_id=doc.id,
                    version_number=doc.current_version,
                    chunk_index=cd["chunk_index"],
                    page_number=cd["page_number"],
                    section_title=cd["section_title"],
                    char_start=cd["char_start"],
                    char_end=cd["char_end"],
                    content=cd["content"],
                    content_hash=chash,
                    token_count=estimate_tokens(cd["content"]),
                    metadata_json={"project": doc.project, "team": doc.team, "source_type": doc.source_type},
                    embedding=vec,
                    embedding_model=emb_model,
                )
                session.add(chunk_row)
                session.flush()
                saved_chunks.append({
                    "id": chunk_row.id,
                    "page_number": chunk_row.page_number,
                    "section_title": chunk_row.section_title,
                    "content": chunk_row.content,
                })

            # Mark completed early enough so cross-document engines can join on status == 'completed'
            extracted = self.extractor.extract_from_document(
                title=doc.title,
                raw_text=latest_ver.raw_text,
                chunks=saved_chunks,
                project=doc.project,
                team=doc.team,
                author=doc.author,
                db=session,
                document_id=doc.id,
            )
            doc.summary = extracted.get("summary") or doc.summary
            doc.tags = extracted.get("tags") or doc.tags
            doc.status = "completed"
            session.commit()

            # Persist organizational memory, decisions, knowledge graph, discoveries, conflicts
            memories = self.memory_service.upsert_memories(
                session, doc, extracted.get("memories") or []
            )
            self.decision_service.record_decisions_from_memories(
                session, doc, memories, extracted.get("memories") or []
            )
            self.graph_service.build_graph_for_document(
                session, doc, extracted.get("entities") or [], memories
            )
            self.discovery_service.run_discovery_for_document(session, doc)
            self.conflict_service.detect_conflicts_for_document(session, doc)
            self.notification_service.notify_original_worker_on_problem(session, doc)

            session.refresh(doc)
            return doc
        except Exception as exc:
            session.rollback()
            doc = session.query(Document).filter(Document.id == document_id).first()
            if doc:
                doc.status = "failed"
                doc.error_message = str(exc)[:1000]
                session.commit()
            raise
        finally:
            if owns_db:
                session.close()
