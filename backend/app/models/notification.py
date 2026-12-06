from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import new_uuid, utcnow


class ProjectNotification(Base):
    __tablename__ = "project_notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    trigger_document_id: Mapped[str] = mapped_column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    historical_document_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)

    problem_title: Mapped[str] = mapped_column(String(512), nullable=False)
    problem_summary: Mapped[str] = mapped_column(Text, default="")

    raised_by_name: Mapped[str] = mapped_column(String(255), nullable=False)
    raised_by_email: Mapped[str] = mapped_column(String(255), default="")

    recipient_user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    recipient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)

    manager_email: Mapped[str] = mapped_column(String(255), default="krishna@godmail.1")
    status: Mapped[str] = mapped_column(String(32), default="pending_reply", index=True)
    # pending_reply | replied | escalated | resolved

    reply_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    replied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    sla_deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    call_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    call_status: Mapped[str] = mapped_column(String(64), default="not_triggered")
    call_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    manager_notified: Mapped[bool] = mapped_column(Boolean, default=False)
    manager_email_status: Mapped[str] = mapped_column(String(64), default="not_sent")
    manager_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class EscalationDispatchLog(Base):
    __tablename__ = "escalation_dispatch_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    notification_id: Mapped[str] = mapped_column(String(36), ForeignKey("project_notifications.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(32), index=True)  # in_app | email | voice_call | manager_email
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(512), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    delivery_status: Mapped[str] = mapped_column(String(64), default="delivered")
    provider: Mapped[str] = mapped_column(String(64), default="local_dispatch_log")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
