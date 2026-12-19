"""Learning math, Wilson CI, leakage exclusion, analytics, briefing PDF, audit, and notifications tests."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.learning_service import wilson_interval


def test_wilson_interval_and_learning_math(client: TestClient, admin_headers: dict):
    low, high = wilson_interval(3, 3)
    assert low is not None and high is not None
    assert 0.4 < low < 0.5 and high == 1.0

    report = client.get("/api/v1/learning/pricing?exclude_deal=1&as_of_date=2026-12-31", headers=admin_headers).json()
    assert "formulas" in report
    by_strat = {s["strategy"]: s for s in report["strategies"]}
    assert by_strat["long-term value"]["won"] == 3
    assert by_strat["long-term value"]["closed"] == 3
    assert by_strat["long-term value"]["win_rate"] == 1.0
    assert by_strat["discount"]["lost"] == 2
    assert by_strat["discount"]["win_rate"] == 0.0

    # Time-based leakage exclusion: before 2026-03-05, Globex EU (May) and Hooli (Apr) are excluded
    early = client.get("/api/v1/learning/pricing?exclude_deal=1&as_of_date=2026-03-05", headers=admin_headers).json()
    early_strat = {s["strategy"]: s for s in early["strategies"]}
    assert early_strat["long-term value"]["won"] == 1


def test_briefing_pdf_dna_notifications_audit_and_analytics(client: TestClient, admin_headers: dict):
    # Briefing refresh + history + PDF export
    ref = client.post("/api/v1/deals/1/briefing/refresh", headers=admin_headers)
    assert ref.status_code == 200
    assert len(ref.json()["sections"]) == 13

    hist = client.get("/api/v1/deals/1/briefing/history", headers=admin_headers).json()
    assert len(hist) >= 1

    pdf = client.get("/api/v1/deals/1/briefing/export/pdf", headers=admin_headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")

    # Deal DNA
    dna = client.get("/api/v1/deals/1/dna", headers=admin_headers).json()
    assert "ABC Software" in dna["competitors"]
    assert dna["pricing_sensitivity"]["level"] == "signalled"

    # Notifications + mark read
    notifs = client.get("/api/v1/notifications", headers=admin_headers).json()
    assert len(notifs) >= 1
    nid = notifs[0]["id"]
    assert client.patch(f"/api/v1/notifications/{nid}/read", headers=admin_headers).json()["is_read"] is True

    # Audit logs (admin only)
    audit = client.get("/api/v1/audit", headers=admin_headers)
    assert audit.status_code == 200 and len(audit.json()) >= 1

    # Detailed analytics + CSV export
    detailed = client.get("/api/v1/analytics/detailed", headers=admin_headers).json()
    assert detailed["kpis"]["deals"]["won"] == 3
    assert detailed["kpis"]["deals"]["lost"] == 2
    assert detailed["kpis"]["deals"]["active"] == 3

    csv_resp = client.get("/api/v1/analytics/export", headers=admin_headers)
    assert csv_resp.status_code == 200
    assert "outcome_distribution" in csv_resp.text


def test_chat_followup_sessions(client: TestClient, admin_headers: dict):
    r1 = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"deal_id": 1, "question": "What security concerns were raised?"},
    ).json()
    sid = r1["session_id"]

    r2 = client.post(
        "/api/v1/chat",
        headers=admin_headers,
        json={"deal_id": 1, "session_id": sid, "question": "What about pricing?"},
    ).json()
    assert r2["session_id"] == sid

    msgs = client.get(f"/api/v1/chat/sessions/{sid}/messages", headers=admin_headers).json()
    assert len(msgs) == 4
