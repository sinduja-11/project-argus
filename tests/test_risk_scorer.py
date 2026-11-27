"""Tests for risk scoring logic, clamping, and mutually exclusive SSL tiers."""
import json
from types import SimpleNamespace

from argus.services.risk_scorer import compute_risk


def _make_result(scanner_type: str, data: dict):
    return SimpleNamespace(scanner_type=scanner_type, raw_data=json.dumps(data))


def test_healthy_target_scores_low():
    results = [
        _make_result("http", {"is_up": True, "status_code": 200}),
        _make_result("ssl", {"is_valid": True, "days_until_expiry": 90}),
        _make_result("port", {"open_count": 2, "ports": [
            {"port": 80, "state": "open", "is_dangerous": False},
            {"port": 443, "state": "open", "is_dangerous": False},
        ]}),
    ]
    score, level = compute_risk(results)
    assert score == 0
    assert level == "Low"


def test_ssl_expiry_tiers_are_mutually_exclusive():
    # Expired (< 0) -> +40 only (not +40+35+20)
    score_exp, _ = compute_risk([_make_result("ssl", {"is_valid": True, "days_until_expiry": -1})])
    assert score_exp == 40

    # < 7 days -> +35 only (not +35+20)
    score_7, _ = compute_risk([_make_result("ssl", {"is_valid": True, "days_until_expiry": 5})])
    assert score_7 == 35

    # < 30 days -> +20 only
    score_30, _ = compute_risk([_make_result("ssl", {"is_valid": True, "days_until_expiry": 20})])
    assert score_30 == 20

    # >= 30 days -> 0
    score_ok, _ = compute_risk([_make_result("ssl", {"is_valid": True, "days_until_expiry": 30})])
    assert score_ok == 0


def test_score_is_clamped_to_100():
    # 40 (down) + 40 (invalid ssl) + 60 (4 dangerous ports * 15) + 10 (>10 open) + 20 (nxdomain) = 170 -> clamped to 100
    results = [
        _make_result("http", {"is_up": False, "status_code": None}),
        _make_result("ssl", {"is_valid": False}),
        _make_result("port", {
            "open_count": 12,
            "ports": [
                {"port": 21, "state": "open", "is_dangerous": True},
                {"port": 23, "state": "open", "is_dangerous": True},
                {"port": 445, "state": "open", "is_dangerous": True},
                {"port": 3389, "state": "open", "is_dangerous": True},
            ],
        }),
        _make_result("dns", {"errors": {"nxdomain": "does not exist"}}),
    ]
    score, level = compute_risk(results)
    assert score == 100
    assert level == "Critical"


def test_medium_and_high_bands():
    # HTTP 404 (+15) + SSL < 30d (+20) = 35 -> Medium
    score_m, level_m = compute_risk([
        _make_result("http", {"is_up": True, "status_code": 404}),
        _make_result("ssl", {"is_valid": True, "days_until_expiry": 15}),
    ])
    assert score_m == 35
    assert level_m == "Medium"

    # HTTP down (+40) + Dangerous port (+15) = 55 -> High
    score_h, level_h = compute_risk([
        _make_result("http", {"is_up": False}),
        _make_result("port", {"open_count": 1, "ports": [{"port": 23, "state": "open", "is_dangerous": True}]}),
    ])
    assert score_h == 55
    assert level_h == "High"
