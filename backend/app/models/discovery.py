from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import new_uuid, utcnow


class ForgottenDiscovery(Base):
    __tablename__ = "forgotten_discoveries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    trigger_document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    trigger_memory_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("memory_items.id", ondelete="SET NULL"), nullable=True)
    historical_document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    historical_memory_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("memory_items.id", ondelete="SET NULL"), nullable=True)
    discovery_type: Mapped[str] = mapped_column(String(64), index=True)
    # reusable_solution | repeated_problem | forgotten_decision | historical_lesson | unused_knowledge | related_discussion
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, default="")
    semantic_score: Mapped[float] = mapped_column(Float, default=0.0)
    entity_overlap_score: Mapped[float] = mapped_column(Float, default=0.0)
    recency_score: Mapped[float] = mapped_column(Float, default=0.0)
    context_score: Mapped[float] = mapped_column(Float, default=0.0)
    relevance_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    shared_entities: Mapped[List[str]] = mapped_column(JSON, default=list)
    citations: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(32), default="new", index=True)  # new | acknowledged | applied | dismissed
    project: Mapped[str] = mapped_column(String(128), default="General", index=True)
    team: Mapped[str] = mapped_column(String(128), default="Engineering", index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
