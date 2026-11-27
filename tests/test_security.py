"""Tests for private/loopback/link-local IP blocking and API-key auth."""
from unittest.mock import patch
import pytest

from argus.config import settings


@pytest.mark.parametrize("ip_val", [
    "127.0.0.1",
    "10.0.0.1",
    "172.16.0.5",
    "192.168.1.1",
    "169.254.169.254",
    "::1",
])
def test_blocks_private_loopback_link_local_ips(client, ip_val):
    res = client.post("/api/targets/", json={
        "name": f"Blocked {ip_val}",
        "target_type": "ip",
        "value": ip_val,
    })
    assert res.status_code == 400
    assert "ALLOW_PRIVATE_TARGETS" in res.json()["detail"]


def test_blocks_hostname_resolving_to_private_ip(client):
    with patch("argus.utils.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 0))]):
        res = client.post("/api/targets/", json={
            "name": "Internal Host",
            "target_type": "domain",
            "value": "internal.example.local",
        })
    assert res.status_code == 400
    assert "127.0.0.1" in res.json()["detail"]


def test_blocks_url_resolving_to_link_local_metadata(client):
    with patch("argus.utils.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("169.254.169.254", 0))]):
        res = client.post("/api/targets/", json={
            "name": "Metadata",
            "target_type": "url",
            "value": "http://metadata.example.com/latest",
        })
    assert res.status_code == 400
    assert "169.254.169.254" in res.json()["detail"]


def test_allow_private_targets_override(client, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_TARGETS", True)
    res = client.post("/api/targets/", json={
        "name": "Localhost Dev",
        "target_type": "ip",
        "value": "127.0.0.1",
    })
    assert res.status_code == 201


def test_api_key_auth_enforced_when_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "ARGUS_API_KEY", "super-secret-key")

    # Missing key -> 401
    assert client.get("/api/targets/").status_code == 401
    # Wrong key -> 401
    assert client.get("/api/targets/", headers={"X-API-Key": "wrong"}).status_code == 401
    # Correct X-API-Key -> 200
    assert client.get("/api/targets/", headers={"X-API-Key": "super-secret-key"}).status_code == 200
    # Correct Bearer token -> 200
    assert client.get(
        "/api/targets/",
        headers={"Authorization": "Bearer super-secret-key"},
    ).status_code == 200
    # HTML dashboard remains accessible
    assert client.get("/").status_code == 200
