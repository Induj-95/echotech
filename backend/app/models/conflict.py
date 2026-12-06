from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import new_uuid, utcnow


class KnowledgeConflict(Base):
    __tablename__ = "knowledge_conflicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conflict_type: Mapped[str] = mapped_column(String(64), index=True)
    # contradictory_decision | conflicting_info | outdated_documentation | changed_requirement | superseded_solution
    severity: Mapped[str] = mapped_column(String(32), default="medium", index=True)  # high | medium | low
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    statement_a: Mapped[str] = mapped_column(Text, nullable=False)
    source_a: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    date_a: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    statement_b: Mapped[str] = mapped_column(Text, nullable=False)
    source_b: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    date_b: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    document_a_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=True)
    document_b_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.75)
    status: Mapped[str] = mapped_column(String(32), default="unresolved", index=True)  # unresolved | resolved | dismissed
    resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    project: Mapped[str] = mapped_column(String(128), default="General", index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
