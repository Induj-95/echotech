from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import OrganizationSettings


@dataclass(frozen=True)
class RuntimeAIConfig:
    ai_provider: str
    embedding_provider: str
    extraction_model: str
    reasoning_model: str
    quality_mode: str
    retrieval_top_k: int
    context_max_tokens: int
    enable_llm_cache: bool
    enable_embedding_cache: bool


def get_runtime_ai_config(db: Optional[Session] = None) -> RuntimeAIConfig:
    cfg = get_settings()
    row: Optional[OrganizationSettings] = None
    if db is not None:
        try:
            row = db.query(OrganizationSettings).filter(OrganizationSettings.id == "default").first()
        except Exception:
            row = None

    raw_ai = (row.ai_provider if row else cfg.ai_provider) or "auto"
    if raw_ai == "auto":
        ai_provider = cfg.resolve_active_llm_provider()
    else:
        ai_provider = raw_ai

    raw_emb = (row.embedding_provider if row else cfg.embedding_provider) or "auto"
    if raw_emb == "auto":
        emb_provider = cfg.resolve_active_embedding_provider()
    else:
        emb_provider = raw_emb

    return RuntimeAIConfig(
        ai_provider=ai_provider,
        embedding_provider=emb_provider,
        extraction_model=(row.extraction_model if row and row.extraction_model else cfg.openai_extraction_model),
        reasoning_model=(row.reasoning_model if row and row.reasoning_model else cfg.openai_reasoning_model),
        quality_mode=(row.quality_mode if row else cfg.quality_mode),
        retrieval_top_k=(row.retrieval_top_k if row else cfg.retrieval_top_k),
        context_max_tokens=(row.context_max_tokens if row else cfg.context_max_tokens),
        enable_llm_cache=(row.enable_llm_cache if row is not None else cfg.enable_llm_cache),
        enable_embedding_cache=(row.enable_embedding_cache if row is not None else cfg.enable_embedding_cache),
    )
