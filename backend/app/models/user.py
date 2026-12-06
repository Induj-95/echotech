from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List

from sqlalchemy import JSON, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="member", nullable=False)  # admin | member
    teams: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    projects: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OrganizationSettings(Base):
    __tablename__ = "organization_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    org_name: Mapped[str] = mapped_column(String(255), default="TRIVORA 2026", nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(64), default="auto", nullable=False)
    embedding_provider: Mapped[str] = mapped_column(String(64), default="auto", nullable=False)
    extraction_model: Mapped[str] = mapped_column(String(128), default="gpt-4o-mini", nullable=False)
    reasoning_model: Mapped[str] = mapped_column(String(128), default="gpt-4o", nullable=False)
    quality_mode: Mapped[str] = mapped_column(String(32), default="balanced", nullable=False)
    retrieval_top_k: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    context_max_tokens: Mapped[int] = mapped_column(Integer, default=2800, nullable=False)
    enable_llm_cache: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enable_embedding_cache: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
