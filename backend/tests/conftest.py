from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated temporary SQLite DB and storage for test suite BEFORE importing app
_tmp_dir = tempfile.mkdtemp(prefix="echo_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test_echo.db'}"
os.environ["LOCAL_STORAGE_PATH"] = str(Path(_tmp_dir) / "uploads")
os.environ["AI_PROVIDER"] = "local"
os.environ["EMBEDDING_PROVIDER"] = "local"
os.environ["SECRET_KEY"] = "test-secret-key-project-echo-2026-suite-32bytes"

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed.demo_dataset import seed_demo_organization  # noqa: E402


@pytest.fixture(scope="session")
def client():
    init_db()
    db = SessionLocal()
    try:
        seed_demo_organization(db)
    finally:
        db.close()

    with TestClient(app) as c:
        yield c


def auth_headers(client: TestClient, email: str, password: str) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
