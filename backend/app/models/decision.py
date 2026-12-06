from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import new_uuid, utcnow


class DecisionRecord(Base):
    __tablename__ = "decision_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    memory_item_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("memory_items.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    decision_summary: Mapped[str] = mapped_column(Text, nullable=False)
    decision_maker: Mapped[str] = mapped_column(String(255), default="Architecture Review Board")
    team: Mapped[str] = mapped_column(String(128), default="Engineering", index=True)
    project: Mapped[str] = mapped_column(String(128), default="General", index=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    reasoning: Mapped[str] = mapped_column(Text, default="")
    alternatives_considered: Mapped[List[str]] = mapped_column(JSON, default=list)
    supporting_evidence: Mapped[List[str]] = mapped_column(JSON, default=list)
    outcome: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)  # active | changed | superseded | reverted
    superseded_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("decision_records.id", ondelete="SET NULL"), nullable=True)
    change_reason: Mapped[str] = mapped_column(Text, default="")
    citations: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
