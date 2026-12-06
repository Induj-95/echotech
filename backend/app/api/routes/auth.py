from __future__ import annotations

import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.user import User
from app.services.authentication_service import AuthenticationService

router = APIRouter(prefix="/auth", tags=["Authentication"])
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        clean = v.strip().lower()
        if not EMAIL_PATTERN.match(clean):
            raise ValueError("Invalid email address format")
        return clean


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    teams: List[str] = Field(default_factory=lambda: ["Engineering"])
    projects: List[str] = Field(default_factory=lambda: ["General"])

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        clean = v.strip().lower()
        if not EMAIL_PATTERN.match(clean):
            raise ValueError("Invalid email address format")
        return clean


class UserUpdateRequest(BaseModel):
    role: Optional[str] = None
    teams: Optional[List[str]] = None
    projects: Optional[List[str]] = None
    is_active: Optional[bool] = None


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "teams": user.teams or [],
        "projects": user.projects or [],
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat(),
    }


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = AuthenticationService.authenticate(db, payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = AuthenticationService.issue_token(user)
    AuthenticationService.log_audit(db, user.id, "user.login", "user", user.id)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    try:
        user = AuthenticationService.create_user(
            db=db,
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
            role="member",
            teams=payload.teams,
            projects=payload.projects,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    token = AuthenticationService.issue_token(user)
    AuthenticationService.log_audit(db, user.id, "user.register", "user", user.id)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.get("/users")
def list_users(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.created_at.asc()).all()
    return {"items": [_serialize_user(u) for u in users]}


@router.patch("/users/{user_id}")
def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.role is not None:
        if payload.role not in {"admin", "member"}:
            raise HTTPException(status_code=400, detail="Role must be 'admin' or 'member'")
        user.role = payload.role
    if payload.teams is not None:
        user.teams = payload.teams
    if payload.projects is not None:
        user.projects = payload.projects
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    AuthenticationService.log_audit(db, admin.id, "user.update", "user", user.id, payload.model_dump(exclude_none=True))
    return _serialize_user(user)
