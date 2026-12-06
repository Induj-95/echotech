from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.notification import EscalationDispatchLog, ProjectNotification
from app.models.user import User
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications & Escalations"])


class ReplyNotificationRequest(BaseModel):
    reply_message: str = Field(min_length=2, max_length=2000)


def _serialize(n: ProjectNotification, logs: list[EscalationDispatchLog]) -> dict:
    return {
        "id": n.id,
        "project": n.project,
        "trigger_document_id": n.trigger_document_id,
        "historical_document_id": n.historical_document_id,
        "problem_title": n.problem_title,
        "problem_summary": n.problem_summary,
        "raised_by_name": n.raised_by_name,
        "raised_by_email": n.raised_by_email,
        "recipient_name": n.recipient_name,
        "recipient_email": n.recipient_email,
        "manager_email": n.manager_email,
        "status": n.status,
        "reply_message": n.reply_message,
        "replied_at": n.replied_at.isoformat() if n.replied_at else None,
        "sla_deadline_at": n.sla_deadline_at.isoformat(),
        "call_triggered": n.call_triggered,
        "call_status": n.call_status,
        "call_triggered_at": n.call_triggered_at.isoformat() if n.call_triggered_at else None,
        "manager_notified": n.manager_notified,
        "manager_email_status": n.manager_email_status,
        "manager_notified_at": n.manager_notified_at.isoformat() if n.manager_notified_at else None,
        "is_demo": n.is_demo,
        "created_at": n.created_at.isoformat(),
        "dispatch_logs": [
            {
                "id": l.id,
                "channel": l.channel,
                "target": l.target,
                "subject": l.subject,
                "body": l.body,
                "delivery_status": l.delivery_status,
                "provider": l.provider,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }


@router.get("")
def list_notifications(
    status: Optional[str] = None,
    project: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = NotificationService()
    # Automatically escalate any overdue unanswered notifications on read
    svc.escalate_if_unanswered(db, force_now=False)

    q = db.query(ProjectNotification)
    if current_user.role != "admin":
        allowed_projects = set(current_user.projects or [])
        q = q.filter(
            (ProjectNotification.recipient_email == current_user.email)
            | (ProjectNotification.raised_by_email == current_user.email)
            | (ProjectNotification.project.in_(allowed_projects))
        )
    if status:
        q = q.filter(ProjectNotification.status == status)
    if project:
        q = q.filter(ProjectNotification.project == project)

    items = q.order_by(ProjectNotification.created_at.desc()).all()
    nids = [n.id for n in items]
    logs = (
        db.query(EscalationDispatchLog)
        .filter(EscalationDispatchLog.notification_id.in_(nids))
        .order_by(EscalationDispatchLog.created_at.asc())
        .all()
        if nids
        else []
    )
    log_map: dict[str, list[EscalationDispatchLog]] = {}
    for l in logs:
        log_map.setdefault(l.notification_id, []).append(l)

    pending_for_me = sum(
        1
        for n in items
        if n.status == "pending_reply" and (n.recipient_email == current_user.email or current_user.role == "admin")
    )

    return {
        "items": [_serialize(n, log_map.get(n.id, [])) for n in items],
        "total": len(items),
        "pending_count": pending_for_me,
    }


@router.post("/{notification_id}/reply")
def reply_notification(
    notification_id: str,
    payload: ReplyNotificationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = NotificationService()
    try:
        n = svc.reply_to_notification(db, notification_id, current_user, payload.reply_message)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    logs = db.query(EscalationDispatchLog).filter(EscalationDispatchLog.notification_id == n.id).all()
    return _serialize(n, logs)


@router.post("/{notification_id}/escalate")
def escalate_notification_now(
    notification_id: str,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = NotificationService()
    escalated = svc.escalate_if_unanswered(db, notification_id=notification_id, force_now=True)
    n = db.query(ProjectNotification).filter(ProjectNotification.id == notification_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    logs = db.query(EscalationDispatchLog).filter(EscalationDispatchLog.notification_id == n.id).all()
    return {"escalated_count": len(escalated), "notification": _serialize(n, logs)}
