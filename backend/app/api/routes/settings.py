from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.runtime_config import get_runtime_ai_config
from app.models.user import OrganizationSettings, User
from app.services.authentication_service import AuthenticationService

router = APIRouter(prefix="/settings", tags=["Settings"])


class UpdateSettingsRequest(BaseModel):
    org_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    ai_provider: Optional[str] = None
    embedding_provider: Optional[str] = None
    extraction_model: Optional[str] = None
    reasoning_model: Optional[str] = None
    quality_mode: Optional[str] = None
    retrieval_top_k: Optional[int] = Field(default=None, ge=1, le=25)
    context_max_tokens: Optional[int] = Field(default=None, ge=400, le=12000)
    enable_llm_cache: Optional[bool] = None
    enable_embedding_cache: Optional[bool] = None


def _get_or_init_org_settings(db: Session) -> OrganizationSettings:
    row = db.query(OrganizationSettings).filter(OrganizationSettings.id == "default").first()
    if not row:
        cfg = get_settings()
        row = OrganizationSettings(
            id="default",
            org_name="TRIVORA 2026",
            ai_provider=cfg.ai_provider,
            embedding_provider=cfg.embedding_provider,
            extraction_model=cfg.openai_extraction_model,
            reasoning_model=cfg.openai_reasoning_model,
            quality_mode=cfg.quality_mode,
            retrieval_top_k=cfg.retrieval_top_k,
            context_max_tokens=cfg.context_max_tokens,
            enable_llm_cache=cfg.enable_llm_cache,
            enable_embedding_cache=cfg.enable_embedding_cache,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.get("")
def get_org_settings(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cfg = get_settings()
    row = _get_or_init_org_settings(db)
    rt = get_runtime_ai_config(db)
    return {
        "org_name": row.org_name,
        "ai_provider": row.ai_provider,
        "embedding_provider": row.embedding_provider,
        "extraction_model": row.extraction_model,
        "reasoning_model": row.reasoning_model,
        "quality_mode": row.quality_mode,
        "retrieval_top_k": row.retrieval_top_k,
        "context_max_tokens": row.context_max_tokens,
        "enable_llm_cache": row.enable_llm_cache,
        "enable_embedding_cache": row.enable_embedding_cache,
        "resolved_llm_provider": rt.ai_provider,
        "resolved_embedding_provider": rt.embedding_provider,
        "credentials_configured": {
            "openai": bool(cfg.openai_api_key),
            "anthropic": bool(cfg.anthropic_api_key),
            "gemini": bool(cfg.gemini_api_key),
        },
        "storage_backend": cfg.storage_backend,
        "database_engine": "postgresql+pgvector" if cfg.is_postgres else "sqlite",
    }


@router.put("")
def update_org_settings(
    payload: UpdateSettingsRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = _get_or_init_org_settings(db)
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    AuthenticationService.log_audit(db, admin.id, "settings.update", "organization_settings", "default")
    return get_org_settings(admin, db)
