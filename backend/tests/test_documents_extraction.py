"""Upload hardening, extraction 15-field schema, memory filters, and fact review tests."""
from __future__ import annotations

import io
from fastapi.testclient import TestClient


def test_upload_validation_magic_bytes_empty_csv(client: TestClient, admin_headers: dict):
    # CSV success
    csv_data = b"date,speaker,notes\n2026-12-01,Customer,\"Customer: This price of $80k exceeds our budget.\""
    ok = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={"deal_id": 6, "date": "2026-12-01"},
        files={"file": ("notes.csv", csv_data, "text/csv")},
    )
    assert ok.status_code == 200
    assert ok.json()["structured"]["pricing"][0]["amount"] == 80000.0

    # Empty text file -> 422
    empty_res = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={"deal_id": 6, "date": "2026-12-01"},
        files={"file": ("empty.txt", b"   \n  ", "text/plain")},
    )
    assert empty_res.status_code == 422

    # Scanned/blank PDF -> 422 mentioning OCR not supported
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.showPage()
    c.save()
    blank_pdf = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={"deal_id": 6, "date": "2026-12-01"},
        files={"file": ("scan.pdf", buf.getvalue(), "application/pdf")},
    )
    assert blank_pdf.status_code == 422
    assert "OCR" in blank_pdf.json()["error"]["message"]

    # Wrong magic bytes for docx
    bad_docx = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={"deal_id": 6, "date": "2026-12-01"},
        files={"file": ("fake.docx", b"NOTAZIP", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert bad_docx.status_code == 422


def test_extraction_unknown_price_is_null_and_fact_review(client: TestClient, admin_headers: dict):
    res = client.post(
        "/api/v1/interactions",
        headers=admin_headers,
        json={
            "deal_id": 6,
            "date": "2026-12-02",
            "source_type": "transcript",
            "source": "discovery_call.txt",
            "text": "Customer: This is expensive and we need SSO integration.\nRep: I will send the architecture brief by 2026-12-05.",
        },
    )
    assert res.status_code == 201
    payload = res.json()
    assert payload["structured"]["pricing"][0]["amount"] is None  # Unknown MUST be None, never 0
    assert payload["structured"]["requirements"]
    assert payload["structured"]["promised_actions"]

    inter_id = payload["interaction_id"]
    detail = client.get(f"/api/v1/interactions/{inter_id}", headers=admin_headers).json()
    fact_id = detail["extracted_facts"][0]["id"]

    rev = client.patch(
        f"/api/v1/interactions/facts/{fact_id}",
        headers=admin_headers,
        json={"review_status": "confirmed"},
    )
    assert rev.status_code == 200
    assert rev.json()["review_status"] == "confirmed"


def test_memory_search_metadata_filters_and_timeline(client: TestClient, admin_headers: dict):
    res = client.get(
        "/api/v1/memory/search?q=expensive&deal_id=1&date_from=2026-08-01&date_to=2026-09-10",
        headers=admin_headers,
    )
    assert res.status_code == 200
    items = res.json()["results"]
    assert items
    assert all(x["deal_id"] == 1 and x["date"] <= "2026-09-10" for x in items)

    tl = client.get("/api/v1/memory/deals/1/timeline", headers=admin_headers).json()
    dates = [x["date"] for x in tl]
    assert dates == sorted(dates)


def test_memory_persistence_across_engine_reopen(tmp_path):
    from app.core.rate_limit import rate_limiter
    from app.db.session import configure_engine
    from app.main import create_app
    from fastapi.testclient import TestClient

    db_file = tmp_path / "persist.db"
    rate_limiter.enabled = False
    configure_engine(f"sqlite:///{db_file}")

    with TestClient(create_app()) as c1:
        tok = c1.post("/api/v1/auth/login", json={"email": "admin@dealmind.demo", "password": "DemoAdmin!2026"}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        res = c1.post(
            "/api/v1/interactions",
            headers=h,
            json={
                "deal_id": 1,
                "date": "2026-12-08",
                "source_type": "crm_note",
                "source": "persist_note.txt",
                "text": "Customer: Persistent memory verification keyword zeta99.",
            },
        )
        assert res.status_code == 201 and res.json()["duplicate"] is False

    # Reopen engine and new app instance against the same SQLite DB
    configure_engine(f"sqlite:///{db_file}")
    with TestClient(create_app()) as c2:
        tok2 = c2.post("/api/v1/auth/login", json={"email": "admin@dealmind.demo", "password": "DemoAdmin!2026"}).json()["access_token"]
        h2 = {"Authorization": f"Bearer {tok2}"}
        mem = c2.get("/api/v1/memory/search?q=zeta99&deal_id=1", headers=h2).json()
        assert any("zeta99" in x["snippet"] for x in mem["results"])
