"""Unit tests for scanners, alert detection, and export endpoints."""
import json
from unittest.mock import MagicMock, patch

from argus.models import ScanResult, Target
from argus.scanners.http_check import check_http
from argus.scanners.port_check import check_ports
from argus.services.alert_service import detect_and_create_alerts


def test_http_check_success():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.history = []
    mock_resp.url = "https://example.com"
    mock_resp.headers = {"server": "nginx", "content-length": "1234"}

    with patch("argus.scanners.http_check.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_resp
        res = check_http("https://example.com")

    assert res["is_up"] is True
    assert res["status_code"] == 200
    assert res["server"] == "nginx"
    assert res["error"] is None


def test_port_check_detects_open_and_closed():
    mock_sock = MagicMock()
    # Port 80 open (0), port 23 closed (111)
    mock_sock.connect_ex.side_effect = [0, 111]

    with patch("argus.scanners.port_check.socket.socket", return_value=mock_sock):
        res = check_ports("93.184.216.34", ports=[80, 23])

    assert res["open_count"] == 1
    assert res["open_ports"] == [80]
    assert res["ports"][1]["is_dangerous"] is True


def test_alert_created_when_site_goes_down(db_session):
    target = Target(name="Test", target_type="ip", value="8.8.8.8")
    db_session.add(target)
    db_session.flush()

    prev = ScanResult(
        target_id=target.id,
        scanner_type="http",
        success=True,
        raw_data=json.dumps({"is_up": True, "status_code": 200}),
    )
    db_session.add(prev)
    db_session.flush()

    curr = ScanResult(
        target_id=target.id,
        scanner_type="http",
        success=False,
        raw_data=json.dumps({"is_up": False, "status_code": None, "error": "timeout"}),
    )
    db_session.add(curr)
    db_session.flush()

    alerts = detect_and_create_alerts(db_session, target, [curr])
    assert len(alerts) == 1
    assert alerts[0].alert_type == "site_down"
    assert alerts[0].severity == "critical"


def test_export_json_and_csv(client):
    client.post("/api/targets/", json={"name": "CF", "target_type": "ip", "value": "1.1.1.1"})
    json_res = client.get("/api/export/json")
    assert json_res.status_code == 200
    assert json_res.json()["total_targets"] == 1

    csv_res = client.get("/api/export/csv")
    assert csv_res.status_code == 200
    assert "scan_id,target_id" in csv_res.text
