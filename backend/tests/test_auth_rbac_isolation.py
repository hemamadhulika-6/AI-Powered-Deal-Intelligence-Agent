"""Auth, RBAC, customer/deal isolation, CRUD, Alembic migration, and persistence tests."""
from __future__ import annotations

from pathlib import Path
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.db.session import SessionLocal, configure_engine
from app.seed.seed_data import seed_database
from tests.conftest import login_headers


def test_alembic_upgrade_and_idempotent_seed(tmp_path):
    db_path = tmp_path / "alembic_check.db"
    db_url = f"sqlite:///{db_path}"
    configure_engine(db_url)

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    from app.core.config import settings
    old_url = settings.DATABASE_URL
    settings.DATABASE_URL = db_url
    try:
        command.upgrade(cfg, "head")
        with SessionLocal() as db:
            first = seed_database(db)
            second = seed_database(db)
            assert first["seeded"] == 1
            assert second["skipped_existing"] == 1
    finally:
        settings.DATABASE_URL = old_url


def test_auth_refresh_me_logout_and_errors(client: TestClient):
    assert client.get("/api/v1/deals").status_code == 401
    bad = client.post("/api/v1/auth/login", json={"email": "admin@dealmind.demo", "password": "wrong"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "unauthorized"

    login = client.post("/api/v1/auth/login", json={"email": "admin@dealmind.demo", "password": "DemoAdmin!2026"}).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "admin"

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200


def test_rbac_and_customer_deal_isolation(client: TestClient):
    rep2_h = login_headers(client, "rep2@dealmind.demo", "DemoRep2!2026")
    viewer_h = login_headers(client, "viewer@dealmind.demo", "DemoViewer!2026")

    # rep2 does NOT own deal 1 (ABC Technologies)
    assert client.get("/api/v1/deals/1", headers=rep2_h).status_code == 403
    assert client.get("/api/v1/deals/1/briefing", headers=rep2_h).status_code == 403
    assert client.get("/api/v1/deals/1/dna", headers=rep2_h).status_code == 403
    assert client.get("/api/v1/deals/1/simulator", headers=rep2_h).status_code == 403

    # rep2 global search and memory search never reveal ABC Technologies
    sr = client.get("/api/v1/search?q=ABC", headers=rep2_h).json()
    assert not any("ABC" in c["name"] for c in sr["customers"])
    mem = client.get("/api/v1/memory/search?q=expensive", headers=rep2_h).json()
    assert all(item["customer_name"] != "ABC Technologies" for item in mem["results"])

    # viewer can read but cannot mutate or read admin audit logs
    assert client.get("/api/v1/deals/1", headers=viewer_h).status_code == 200
    assert client.post("/api/v1/customers", headers=viewer_h, json={"name": "Blocked Corp"}).status_code == 403
    assert client.put("/api/v1/deals/1/outcome", headers=viewer_h, json={"status": "won"}).status_code == 403
    assert client.get("/api/v1/audit", headers=viewer_h).status_code == 403


def test_customer_and_deal_crud_delete_confirm_and_filters(client: TestClient, admin_headers: dict):
    c_res = client.post(
        "/api/v1/customers",
        headers=admin_headers,
        json={"name": "Acme Horizon", "industry": "Energy", "size_band": "500-1000"},
    )
    assert c_res.status_code == 201
    cid = c_res.json()["id"]

    d_res = client.post(
        "/api/v1/deals",
        headers=admin_headers,
        json={"customer_id": cid, "name": "Horizon Grid Deal", "value": 150000, "stage": "discovery"},
    )
    assert d_res.status_code == 201
    did = d_res.json()["id"]

    filtered = client.get("/api/v1/deals?stage=discovery&min_value=100000", headers=admin_headers).json()
    assert any(d["id"] == did for d in filtered)

    # Delete requires confirm=true
    assert client.delete(f"/api/v1/deals/{did}", headers=admin_headers).status_code == 400
    assert client.delete(f"/api/v1/deals/{did}?confirm=true", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/v1/customers/{cid}?confirm=true", headers=admin_headers).status_code == 200
