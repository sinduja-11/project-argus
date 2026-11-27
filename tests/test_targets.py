"""Tests for target CRUD API, limits, and dashboard HTML routes."""
from unittest.mock import patch


def test_list_targets_empty(client):
    res = client.get("/api/targets/")
    assert res.status_code == 200
    assert res.json() == []


def test_create_and_get_target(client):
    with patch("argus.utils.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]):
        res = client.post("/api/targets/", json={
            "name": "Example",
            "target_type": "domain",
            "value": "example.com",
            "scan_interval_minutes": 30,
        })
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Example"
    assert data["risk_level"] == "Unknown"

    get_res = client.get(f"/api/targets/{data['id']}")
    assert get_res.status_code == 200
    assert get_res.json()["value"] == "example.com"


def test_duplicate_target_returns_409(client):
    payload = {"name": "Public DNS", "target_type": "ip", "value": "8.8.8.8"}
    assert client.post("/api/targets/", json=payload).status_code == 201
    res = client.post("/api/targets/", json=payload)
    assert res.status_code == 409


def test_invalid_target_type_returns_422(client):
    res = client.post("/api/targets/", json={
        "name": "Bad",
        "target_type": "ftp",
        "value": "example.com",
    })
    assert res.status_code == 422


def test_update_and_delete_target(client):
    res = client.post("/api/targets/", json={
        "name": "Cloudflare",
        "target_type": "ip",
        "value": "1.1.1.1",
    })
    tid = res.json()["id"]

    patch_res = client.patch(f"/api/targets/{tid}", json={"name": "CF DNS", "is_active": False})
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "CF DNS"
    assert patch_res.json()["is_active"] is False

    del_res = client.delete(f"/api/targets/{tid}")
    assert del_res.status_code == 204
    assert client.get(f"/api/targets/{tid}").status_code == 404


def test_max_targets_limit(client, monkeypatch):
    from argus.config import settings
    monkeypatch.setattr(settings, "MAX_TARGETS", 1)

    res1 = client.post("/api/targets/", json={"name": "T1", "target_type": "ip", "value": "8.8.8.8"})
    assert res1.status_code == 201

    res2 = client.post("/api/targets/", json={"name": "T2", "target_type": "ip", "value": "1.1.1.1"})
    assert res2.status_code == 400
    assert "Maximum target limit" in res2.json()["detail"]


def test_dashboard_html_routes_load(client):
    res = client.post("/api/targets/", json={"name": "CF", "target_type": "ip", "value": "1.1.1.1"})
    tid = res.json()["id"]

    assert client.get("/").status_code == 200
    assert "Security Operations Center" in client.get("/").text
    assert client.get(f"/targets/{tid}").status_code == 200
    assert client.get("/alerts-view").status_code == 200
