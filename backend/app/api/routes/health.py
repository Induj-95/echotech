from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.cache import get_cache
from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    cache = get_cache()
    return {
        "status": "healthy" if db_ok else "degraded",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": "postgresql+pgvector" if settings.is_postgres else "sqlite",
        "database_connected": db_ok,
        "cache_backend": cache.backend_name,
        "active_llm_provider": settings.resolve_active_llm_provider(),
        "active_embedding_provider": settings.resolve_active_embedding_provider(),
    }
