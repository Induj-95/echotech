from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.audit import AuditEvent
from app.models.document import Document
from app.models.user import User


class AuthenticationService:
    """Handles user authentication, RBAC, and project/team access enforcement."""

    @staticmethod
    def create_user(
        db: Session,
        email: str,
        full_name: str,
        password: str,
        role: str = "member",
        teams: Optional[List[str]] = None,
        projects: Optional[List[str]] = None,
    ) -> User:
        existing = db.query(User).filter(User.email == email.lower().strip()).first()
        if existing:
            raise ValueError(f"User with email '{email}' already exists")
        user = User(
            email=email.lower().strip(),
            full_name=full_name.strip(),
            hashed_password=hash_password(password),
            role=role if role in {"admin", "member"} else "member",
            teams=teams or ["Engineering"],
            projects=projects or ["General"],
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def authenticate(db: Session, email: str, password: str) -> Optional[User]:
        user = db.query(User).filter(User.email == email.lower().strip()).first()
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    @staticmethod
    def issue_token(user: User) -> str:
        return create_access_token(
            subject=user.id,
            role=user.role,
            teams=user.teams,
            projects=user.projects,
        )

    @staticmethod
    def user_can_access_document(user: User, doc: Document) -> bool:
        if user.role == "admin":
            return True
        if doc.access_level == "public_org":
            return True
        user_teams = set(user.teams or [])
        user_projects = set(user.projects or [])
        if doc.access_level == "team":
            allowed = set(doc.allowed_teams or ([doc.team] if doc.team else []))
            return bool(user_teams & allowed)
        if doc.access_level == "project":
            allowed_proj = set(doc.allowed_projects or ([doc.project] if doc.project else []))
            allowed_team = set(doc.allowed_teams or [])
            return bool((user_projects & allowed_proj) or (user_teams & allowed_team))
        return False

    @staticmethod
    def filter_accessible_doc_ids(db: Session, user: User) -> List[str]:
        docs = db.query(Document).all()
        return [d.id for d in docs if AuthenticationService.user_can_access_document(user, d)]

    @staticmethod
    def log_audit(
        db: Session,
        user_id: Optional[str],
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        details: Optional[dict] = None,
    ) -> None:
        event = AuditEvent(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
        )
        db.add(event)
        db.commit()
