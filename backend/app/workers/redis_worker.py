from __future__ import annotations

import json
import logging
import time

import redis

from app.core.config import get_settings
from app.core.database import init_db
from app.services.document_ingestion_service import DocumentIngestionService
from app.workers.task_runner import REDIS_QUEUE_KEY

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("project_echo.redis_worker")


def run_worker() -> None:
    settings = get_settings()
    if not settings.redis_url:
        raise RuntimeError("REDIS_URL must be configured to run the Redis ingestion worker")

    init_db()
    client = redis.from_url(settings.redis_url, decode_responses=True)
    ingestor = DocumentIngestionService()
    logger.info("Project Echo Redis worker listening on %s", REDIS_QUEUE_KEY)

    while True:
        try:
            item = client.blpop(REDIS_QUEUE_KEY, timeout=5)
            if not item:
                continue
            _queue, raw = item
            payload = json.loads(raw)
            doc_id = payload.get("document_id")
            if doc_id:
                logger.info("Processing queued document %s", doc_id)
                ingestor.process_document_sync(doc_id)
        except KeyboardInterrupt:
            logger.info("Shutting down Redis worker")
            break
        except Exception as exc:
            logger.exception("Worker error: %s", exc)
            time.sleep(2)


if __name__ == "__main__":
    run_worker()
