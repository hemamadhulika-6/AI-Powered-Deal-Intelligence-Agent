"""Pytest configuration and isolated temporary SQLite database fixtures."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point DB & upload dir to temp locations before importing app
_TMP_DIR = tempfile.mkdtemp(prefix="dealmind_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'test_dealmind.db'}"
os.environ["UPLOAD_DIR"] = str(Path(_TMP_DIR) / "uploads")
os.environ["APP_ENV"] = "test"
os.environ["AI_PROVIDER"] = "local"
os.environ["DEMO_MODE"] = "true"

from app.core.rate_limit import rate_limiter  # noqa: E402
from app.db.session import SessionLocal, configure_engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed.seed_data import seed_database  # noqa: E402


@pytest.fixture(scope="function")
def client(tmp_path):
    db_file = tmp_path / "dealmind_case.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    os.environ["UPLOAD_DIR"] = str(upload_dir)

    from app.core.config import settings

    settings.UPLOAD_DIR = str(upload_dir)
    configure_engine(f"sqlite:///{db_file}")
    rate_limiter.clear()
    rate_limiter.enabled = False

    app = create_app()
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@dealmind.demo", "password": "DemoAdmin!2026"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}
