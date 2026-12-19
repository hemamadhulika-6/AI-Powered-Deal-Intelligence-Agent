"""Preserved 10 core tests adapted faithfully from original tests/test_app.py and tests/test_v2.py."""
from __future__ import annotations

import io
from fastapi.testclient import TestClient

from app.core.config import settings

T = b"Customer: We need a discount; our CFO approval is pending.\nRep: Let me explain the long-term value."


def _up(client: TestClient, headers: dict, name: str, data: bytes, did: int = 6):
    return client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={"deal_id": did, "date": "2026-12-01"},
        files={"file": (name, data)},
    )


def test_chat_abc_objections_with_sources(client: TestClient, admin_headers: dict):
    r = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"deal_id": 1, "question": "What were the customer's previous objections?"},
    ).json()
    txt = " ".join(r["confirmed_facts"])
    for cat in ("pricing", "competitor", "security", "approval"):
        assert cat in txt
    assert "2026-09-01 · meeting_1.txt" in txt
    assert r["mode"] == "local-deterministic"


def test_isolation(client: TestClient, admin_headers: dict):
    r = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"deal_id": 2, "question": "any objections or security?"},
    ).json()
    assert "ABC Software" not in str(r) and "Sales Director" not in str(r)


def test_unknown_info(client: TestClient, admin_headers: dict):
    r = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"deal_id": 5, "question": "What colour is their helicopter?"},
    ).json()
    assert "No stored information" in r["answer"]


def test_learning_counts_and_leakage(client: TestClient, admin_headers: dict):
    res = client.get("/api/v1/learning/pricing?exclude_deal=1", headers=admin_headers).json()
    s = {x["strategy"]: x for x in res["strategies"]}
    assert s["long-term value"]["won"] >= 2
    assert s["discount"]["lost"] == 2 and s["discount"]["win_rate"] == 0.0
    assert "limited" in s["discount"]["evidence"]
    assert "moderate" in s["long-term value"]["evidence"]


def test_duplicate_and_persistence(client: TestClient, admin_headers: dict):
    body = {
        "deal_id": 6,
        "date": "2026-11-05",
        "source_type": "transcript",
        "source": "x.txt",
        "text": "Customer: Security concerns here.",
    }
    r1 = client.post("/api/v1/interactions", headers=admin_headers, json=body)
    assert r1.status_code == 201
    assert r1.json()["duplicate"] is False

    r2 = client.post("/api/v1/interactions", headers=admin_headers, json=body)
    assert r2.status_code == 201
    assert r2.json()["duplicate"] is True


def test_briefing_risks_dashboard(client: TestClient, admin_headers: dict):
    b = client.get("/api/v1/deals/1/briefing", headers=admin_headers).json()
    assert b["objections"] and b["historical_strategy_outcomes"]["pricing"]
    assert len(b["sections"]) == 13

    risks = client.get("/api/v1/deals/1/risks", headers=admin_headers).json()
    assert any("heuristic" in r["type"] for r in risks["risks"])

    dash = client.get("/api/v1/analytics/dashboard", headers=admin_headers).json()
    assert dash["customers"] == 6
    assert dash["interactions"] >= 30

    assert client.get("/api/v1/deals/999/briefing", headers=admin_headers).status_code == 404


def test_txt_pdf_docx_uploads(client: TestClient, admin_headers: dict):
    assert _up(client, admin_headers, "a.txt", T).json()["extracted"]

    import docx

    d = docx.Document()
    d.add_paragraph("Customer: Security concerns raised.")
    b_docx = io.BytesIO()
    d.save(b_docx)
    assert _up(client, admin_headers, "b.docx", b_docx.getvalue()).json()["extracted"][0]["category"] == "security"

    from reportlab.pdfgen import canvas

    b_pdf = io.BytesIO()
    c = canvas.Canvas(b_pdf)
    c.drawString(50, 750, "Customer: This is too expensive.")
    c.save()
    assert _up(client, admin_headers, "c.pdf", b_pdf.getvalue()).json()["extracted"][0]["category"] == "pricing"


def test_bad_uploads(client: TestClient, admin_headers: dict):
    assert _up(client, admin_headers, "x.exe", b"hi").status_code == 415
    assert _up(client, admin_headers, "big.txt", b"a" * (settings.max_upload_bytes + 1)).status_code == 413
    assert _up(client, admin_headers, "e.pdf", b"not a pdf").status_code == 422


def test_stakeholders_recovery_simulator_outcome(client: TestClient, admin_headers: dict):
    s = client.get("/api/v1/deals/1/stakeholders", headers=admin_headers).json()["stakeholders"]
    assert any(x["role"] == "Sales Director" and x["pending_approval"] for x in s)

    r = client.get("/api/v1/recovery", headers=admin_headers).json()
    assert r["lost_deals"] == 2 and r["strategies_in_lost_deals"]["discount"] == 2
    assert any(w["deal_id"] == 1 for w in r["active_deals_to_review"])

    assert client.get("/api/v1/deals/1/simulator", headers=admin_headers).json()["questions"]

    ok = client.put("/api/v1/deals/6/outcome", headers=admin_headers, json={"status": "lost"})
    assert ok.status_code == 200
    assert client.get("/api/v1/recovery", headers=admin_headers).json()["lost_deals"] == 3
    assert client.put("/api/v1/deals/6/outcome", headers=admin_headers, json={"status": "bogus"}).status_code == 422


def test_health_and_system_status(client: TestClient, admin_headers: dict):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["ai_mode"] == "local-deterministic"
    st = client.get("/api/v1/system/status", headers=admin_headers).json()
    assert st["vector_search_enabled"] is False
    assert "SQLite fallback" in st["vector_status_message"]
