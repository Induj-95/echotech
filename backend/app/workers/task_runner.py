from __future__ import annotations

import json
import logging
from fastapi import BackgroundTasks

from app.core.config import get_settings
from app.services.document_ingestion_service import DocumentIngestionService

logger = logging.getLogger("project_echo.worker")
REDIS_QUEUE_KEY = "echo:ingestion_queue"


def enqueue_document_processing(background_tasks: BackgroundTasks, document_id: str) -> str:
    """Coordinate background ingestion via Redis queue when available, else FastAPI BackgroundTasks."""
    settings = get_settings()
    if settings.redis_url:
        try:
            import redis

            client = redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1.0)
            client.ping()
            client.rpush(REDIS_QUEUE_KEY, json.dumps({"document_id": document_id}))
            return "redis_queued"
        except Exception as exc:
            logger.warning("Redis queue unavailable (%s); falling back to FastAPI BackgroundTasks", exc)

    def _run() -> None:
        svc = DocumentIngestionService()
        try:
            svc.process_document_sync(document_id)
        except Exception as exc:
            logger.exception("Background ingestion failed for %s: %s", document_id, exc)

    background_tasks.add_task(_run)
    return "background_task_queued"
