"""Risk scoring: convert scan results into a 0-100 score and a text level."""
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from argus.models import ScanResult

# (inclusive lower, inclusive upper) → label
_BANDS: list[tuple[int, int, str]] = [
    (76, 100, "Critical"),
    (51, 75,  "High"),
    (26, 50,  "Medium"),
    (0,  25,  "Low"),
]


def compute_risk(scan_results: list) -> tuple[int, str]:
    """
    Compute a risk score from the most recent scan results.

    Rules (additive, capped at 100):
      HTTP down           → +40
      HTTP 4xx            → +15
      SSL invalid/error   → +40
      SSL expires < 7d    → +35
      SSL expires < 30d   → +20
      Dangerous port open → +15 each  (Telnet/FTP/SMB/RDP)
      Many open ports (>10) → +10
      Many open ports (>5)  → +5
      DNS NXDOMAIN        → +20

    Returns (score: int, level: str).
    """
    score = 0

    for result in scan_results:
        if not result.raw_data:
            continue
        try:
            data = json.loads(result.raw_data)
        except (json.JSONDecodeError, TypeError):
            continue

        stype = result.scanner_type

        if stype == "http":
            if not data.get("is_up", True):
                score += 40
            elif (data.get("status_code") or 0) >= 400:
                score += 15

        elif stype == "ssl":
            if not data.get("is_valid", True):
                score += 40
            else:
                days = data.get("days_until_expiry")
                if days is not None:
                    if days < 0:
                        score += 40  # already expired
                    elif days < 7:
                        score += 35
                    elif days < 30:
                        score += 20

        elif stype == "port":
            ports = data.get("ports", [])
            dangerous_open = sum(
                1 for p in ports
                if p.get("state") == "open" and p.get("is_dangerous")
            )
            score += dangerous_open * 15
            open_count = data.get("open_count", 0)
            if open_count > 10:
                score += 10
            elif open_count > 5:
                score += 5

        elif stype == "dns":
            errs = data.get("errors") or {}
            if "nxdomain" in errs:
                score += 20

    score = max(0, min(score, 100))
    level = next(label for lo, hi, label in _BANDS if lo <= score <= hi)
    return score, level
