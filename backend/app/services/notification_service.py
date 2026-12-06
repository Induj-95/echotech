from __future__ import annotations

import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.discovery import ForgottenDiscovery
from app.models.document import Document
from app.models.knowledge import MemoryItem
from app.models.notification import EscalationDispatchLog, ProjectNotification
from app.models.user import User


class NotificationService:
    """Notifies original project contributors when a new worker faces a problem,
    and escalates unanswered notifications with a voice call + manager email."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def notify_original_worker_on_problem(
        self, db: Session, trigger_doc: Document
    ) -> Optional[ProjectNotification]:
        # Identify problem memories in the newly ingested document
        problems = (
            db.query(MemoryItem)
            .filter(
                MemoryItem.document_id == trigger_doc.id,
                MemoryItem.memory_type == "unresolved_problem",
            )
            .all()
        )
        if not problems and "incident" not in (trigger_doc.category or "").lower():
            return None

        primary_problem = problems[0] if problems else None
        problem_title = primary_problem.title if primary_problem else trigger_doc.title
        problem_summary = (
            primary_problem.content if primary_problem else (trigger_doc.summary or trigger_doc.title)
        )

        # Find the first / original worker on the SAME project (earliest doc by a different author)
        first_project_doc = (
            db.query(Document)
            .filter(
                Document.project == trigger_doc.project,
                Document.id != trigger_doc.id,
                Document.status == "completed",
                Document.author != trigger_doc.author,
            )
            .order_by(Document.document_date.asc())
            .first()
        )

        # Fallback: check ForgottenDiscovery historical document if another project solved a similar problem
        if first_project_doc is None:
            disc = (
                db.query(ForgottenDiscovery)
                .filter(ForgottenDiscovery.trigger_document_id == trigger_doc.id)
                .order_by(ForgottenDiscovery.relevance_score.desc())
                .first()
            )
            if disc:
                cand_doc = db.query(Document).filter(Document.id == disc.historical_document_id).first()
                if cand_doc and cand_doc.author != trigger_doc.author:
                    first_project_doc = cand_doc

        if first_project_doc is None or not first_project_doc.author or first_project_doc.author == "Unknown":
            return None

        # Avoid duplicate notification for the same trigger document
        existing = (
            db.query(ProjectNotification)
            .filter(ProjectNotification.trigger_document_id == trigger_doc.id)
            .first()
        )
        if existing:
            return existing

        recipient_user = (
            db.query(User)
            .filter(User.full_name.ilike(first_project_doc.author.strip()))
            .first()
        )
        raiser_user = (
            db.query(User)
            .filter(User.full_name.ilike(trigger_doc.author.strip()))
            .first()
        )
        manager_user = db.query(User).filter(User.role == "admin").order_by(User.created_at.asc()).first()
        manager_email = manager_user.email if manager_user else self.settings.default_manager_email

        recipient_email = (
            recipient_user.email
            if recipient_user
            else f"{first_project_doc.author.lower().replace(' ', '.')}@trivora.io"
        )
        now = datetime.now(timezone.utc)
        deadline = now + timedelta(minutes=self.settings.notification_sla_minutes)

        notif = ProjectNotification(
            project=trigger_doc.project,
            trigger_document_id=trigger_doc.id,
            historical_document_id=first_project_doc.id,
            problem_title=problem_title[:500],
            problem_summary=problem_summary[:800],
            raised_by_name=trigger_doc.author,
            raised_by_email=raiser_user.email if raiser_user else "",
            recipient_user_id=recipient_user.id if recipient_user else None,
            recipient_name=first_project_doc.author,
            recipient_email=recipient_email,
            manager_email=manager_email,
            status="pending_reply",
            sla_deadline_at=deadline,
            is_demo=trigger_doc.is_demo,
        )
        db.add(notif)
        db.flush()

        subject = f"[Project Echo] {trigger_doc.project}: {trigger_doc.author} needs help with '{problem_title[:80]}'"
        body = (
            f"Hi {first_project_doc.author},\n\n"
            f"{trigger_doc.author} is working on {trigger_doc.project} and encountered a problem: {problem_summary[:400]}\n"
            f"You previously worked on '{first_project_doc.title}'. Please reply in Project Echo within "
            f"{self.settings.notification_sla_minutes} minutes; otherwise a call will be placed and "
            f"manager ({manager_email}) will be notified by email."
        )
        email_status, email_provider = self._send_email_or_log(recipient_email, subject, body)
        db.add(
            EscalationDispatchLog(
                notification_id=notif.id,
                channel="in_app",
                target=recipient_email,
                subject=subject,
                body=body,
                delivery_status="delivered",
                provider="project_echo_inbox",
            )
        )
        db.add(
            EscalationDispatchLog(
                notification_id=notif.id,
                channel="email",
                target=recipient_email,
                subject=subject,
                body=body,
                delivery_status=email_status,
                provider=email_provider,
            )
        )
        db.commit()
        db.refresh(notif)
        return notif

    def reply_to_notification(
        self, db: Session, notification_id: str, user: User, reply_message: str
    ) -> ProjectNotification:
        notif = db.query(ProjectNotification).filter(ProjectNotification.id == notification_id).first()
        if not notif:
            raise ValueError("Notification not found")
        if user.role != "admin" and notif.recipient_user_id not in {None, user.id} and notif.recipient_email != user.email:
            raise PermissionError("Only the notified contributor or an admin can reply")

        notif.reply_message = reply_message.strip()
        notif.replied_at = datetime.now(timezone.utc)
        notif.status = "replied"
        db.add(
            EscalationDispatchLog(
                notification_id=notif.id,
                channel="in_app",
                target=notif.raised_by_email or notif.raised_by_name,
                subject=f"Reply from {user.full_name} on {notif.project}",
                body=reply_message.strip(),
                delivery_status="delivered",
                provider="project_echo_inbox",
            )
        )
        db.commit()
        db.refresh(notif)
        return notif

    def escalate_if_unanswered(
        self, db: Session, notification_id: Optional[str] = None, force_now: bool = False
    ) -> List[ProjectNotification]:
        now = datetime.now(timezone.utc)
        q = db.query(ProjectNotification).filter(ProjectNotification.status == "pending_reply")
        if notification_id:
            q = q.filter(ProjectNotification.id == notification_id)

        pending = q.all()
        escalated: List[ProjectNotification] = []
        for notif in pending:
            deadline = notif.sla_deadline_at
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            if not force_now and deadline > now:
                continue

            # 1. Trigger Voice Call to the original contributor who did not reply
            call_status, call_provider = self._place_voice_call_or_log(notif)
            notif.call_triggered = True
            notif.call_status = call_status
            notif.call_triggered_at = now

            call_body = (
                f"Automated escalation call to {notif.recipient_name} ({notif.recipient_email}) "
                f"regarding unanswered problem on {notif.project}: {notif.problem_title}"
            )
            db.add(
                EscalationDispatchLog(
                    notification_id=notif.id,
                    channel="voice_call",
                    target=notif.recipient_email,
                    subject=f"Voice Call Alert — {notif.project}",
                    body=call_body,
                    delivery_status=call_status,
                    provider=call_provider,
                )
            )

            # 2. Send Escalation Email to the Manager
            mgr_subject = f"[ESCALATION] {notif.project}: No reply from {notif.recipient_name} — Call initiated"
            mgr_body = (
                f"Manager Escalation Notice,\n\n"
                f"{notif.raised_by_name} encountered a problem on {notif.project}: '{notif.problem_title}'.\n"
                f"Original project contributor {notif.recipient_name} ({notif.recipient_email}) has not replied "
                f"within the SLA window.\n\n"
                f"Actions taken:\n"
                f"- Escalation call status: {call_status} ({call_provider})\n"
                f"- Manager alert dispatched to: {notif.manager_email}\n"
            )
            mgr_status, mgr_provider = self._send_email_or_log(notif.manager_email, mgr_subject, mgr_body)
            notif.manager_notified = True
            notif.manager_email_status = mgr_status
            notif.manager_notified_at = now
            notif.status = "escalated"

            db.add(
                EscalationDispatchLog(
                    notification_id=notif.id,
                    channel="manager_email",
                    target=notif.manager_email,
                    subject=mgr_subject,
                    body=mgr_body,
                    delivery_status=mgr_status,
                    provider=mgr_provider,
                )
            )
            escalated.append(notif)

        if escalated:
            db.commit()
        return escalated

    def _send_email_or_log(self, to_email: str, subject: str, body: str) -> Tuple[str, str]:
        if self.settings.smtp_host and self.settings.smtp_user and self.settings.smtp_password:
            try:
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = self.settings.smtp_from_email
                msg["To"] = to_email
                msg.set_content(body)
                with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as server:
                    server.starttls()
                    server.login(self.settings.smtp_user, self.settings.smtp_password)
                    server.send_message(msg)
                return "sent_via_smtp", "smtp"
            except Exception as exc:
                return f"smtp_error:{str(exc)[:40]}", "smtp"
        return "queued_smtp_unconfigured", "local_dispatch_log"

    def _place_voice_call_or_log(self, notif: ProjectNotification) -> Tuple[str, str]:
        if (
            self.settings.twilio_account_sid
            and self.settings.twilio_auth_token
            and self.settings.twilio_from_number
            and self.settings.default_escalation_phone
        ):
            try:
                twiml = (
                    f"<Response><Say>Project Echo escalation alert. {notif.raised_by_name} needs your "
                    f"assistance on {notif.project} regarding {notif.problem_title}.</Say></Response>"
                )
                url = f"https://api.twilio.com/2010-04-01/Accounts/{self.settings.twilio_account_sid}/Calls.json"
                resp = httpx.post(
                    url,
                    auth=(self.settings.twilio_account_sid, self.settings.twilio_auth_token),
                    data={
                        "To": self.settings.default_escalation_phone,
                        "From": self.settings.twilio_from_number,
                        "Twiml": twiml,
                    },
                    timeout=10.0,
                )
                resp.raise_for_status()
                return "placed_via_twilio", "twilio_voice"
            except Exception as exc:
                return f"twilio_error:{str(exc)[:40]}", "twilio_voice"
        return "queued_twilio_unconfigured", "local_dispatch_log"
