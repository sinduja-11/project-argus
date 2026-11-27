"""Tests for SOC alert triage, SLA tracking, demo mode, and stats endpoints."""
from argus.models import Alert, Target


def test_triage_status_lifecycle_and_notes(client, db_session):
    target = Target(name="Gateway", target_type="ip", value="1.1.1.1")
    db_session.add(target)
    db_session.flush()

    alert = Alert(
        target_id=target.id,
        alert_type="port_opened",
        message="New port 22 open",
        severity="high",
        triage_status="new",
    )
    db_session.add(alert)
    db_session.commit()
    aid = alert.id

    # Patch triage to investigating with analyst
    patch_res = client.patch(
        f"/api/alerts/{aid}/triage",
        json={"triage_status": "investigating", "assigned_to": "analyst_bob", "notes": "Checking firewall logs"},
    )
    assert patch_res.status_code == 200
    data = patch_res.json()
    assert data["triage_status"] == "investigating"
    assert data["assigned_to"] == "analyst_bob"
    assert "firewall logs" in data["notes"]
    assert data["is_acknowledged"] is False

    # Mark resolved -> auto-acknowledges
    res_res = client.patch(
        f"/api/alerts/{aid}/triage",
        json={"triage_status": "resolved"},
    )
    assert res_res.status_code == 200
    assert res_res.json()["is_acknowledged"] is True
    assert res_res.json()["resolved_at"] is not None


def test_invalid_triage_status_rejected(client, db_session):
    alert = Alert(target_id=None, alert_type="dns_changed", message="test", severity="low")
    db_session.add(alert)
    db_session.commit()

    res = client.patch(f"/api/alerts/{alert.id}/triage", json={"triage_status": "not_a_valid_status"})
    assert res.status_code == 422


def test_stats_and_history_endpoints(client, db_session):
    db_session.add(Target(name="T1", target_type="ip", value="8.8.8.8", risk_score=50, risk_level="Medium"))
    db_session.add(Alert(target_id=None, alert_type="test", message="m", severity="critical", triage_status="new"))
    db_session.commit()

    stats_res = client.get("/api/alerts/stats")
    assert stats_res.status_code == 200
    data = stats_res.json()
    assert data["total_targets"] >= 1
    assert data["critical_alerts"] >= 1
    assert data["avg_risk_score"] == 50.0

    hist_res = client.get("/api/alerts/history?days=5")
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 5


def test_demo_mode_injects_and_removes_simulated_alerts(client):
    # Enable demo mode
    en_res = client.post("/api/alerts/demo/enable")
    assert en_res.status_code == 200
    assert en_res.json()["demo_mode"] is True

    # Check simulated alerts exist in queue
    q_res = client.get("/api/alerts/")
    assert q_res.status_code == 200
    simulated = [a for a in q_res.json() if a.get("is_simulated")]
    assert len(simulated) > 0

    # Disable demo mode
    dis_res = client.post("/api/alerts/demo/disable")
    assert dis_res.status_code == 200
    assert dis_res.json()["demo_mode"] is False

    # Check simulated alerts removed
    q_res2 = client.get("/api/alerts/")
    simulated2 = [a for a in q_res2.json() if a.get("is_simulated")]
    assert len(simulated2) == 0


def test_soc_pages_load_cleanly(client, db_session):
    db_session.add(Target(name="Asset1", target_type="ip", value="1.0.0.1"))
    db_session.commit()

    assert client.get("/").status_code == 200
    assert "Security Operations Center" in client.get("/").text
    assert client.get("/queue").status_code == 200
    assert "Alert Triage Queue" in client.get("/queue").text
    assert client.get("/targets-view").status_code == 200
    assert "Perimeter Target Inventory" in client.get("/targets-view").text
    assert client.get("/reports").status_code == 200
    assert "SOC Compliance & Audit Reports" in client.get("/reports").text
