from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import new_uuid, utcnow


class GraphNode(Base):
    __tablename__ = "graph_nodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    node_type: Mapped[str] = mapped_column(String(64), index=True)
    # employee | team | project | document | decision | event | problem | solution | technology
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    canonical_key: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    properties: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    project: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    team: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    mention_count: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GraphEdge(Base):
    __tablename__ = "graph_edges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    source_node_id: Mapped[str] = mapped_column(String(36), ForeignKey("graph_nodes.id", ondelete="CASCADE"), index=True)
    target_node_id: Mapped[str] = mapped_column(String(36), ForeignKey("graph_nodes.id", ondelete="CASCADE"), index=True)
    relation_type: Mapped[str] = mapped_column(String(64), index=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    evidence_document_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    evidence_excerpt: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
