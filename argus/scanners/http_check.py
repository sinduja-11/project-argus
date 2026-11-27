"""HTTP uptime and status scanner."""
from datetime import datetime

import httpx

from argus.config import settings


def check_http(url: str) -> dict:
    """
    Perform an HTTP GET to *url* and return a dict with:
      is_up, status_code, response_time_ms, redirect_chain, final_url,
      server, content_length, error
    """
    start = datetime.now()
    try:
        with httpx.Client(
            timeout=settings.HTTP_TIMEOUT,
            follow_redirects=True,
            verify=False,  # SSL validity is handled by the ssl scanner
        ) as client:
            response = client.get(url)
            elapsed_ms = round((datetime.now() - start).total_seconds() * 1000, 2)
            return {
                "is_up": response.status_code < 500,
                "status_code": response.status_code,
                "response_time_ms": elapsed_ms,
                "redirect_chain": [str(r.url) for r in response.history],
                "final_url": str(response.url),
                "server": response.headers.get("server", ""),
                "content_length": int(response.headers.get("content-length", 0) or 0),
                "error": None,
            }
    except httpx.TimeoutException:
        return _err("Request timed out")
    except httpx.ConnectError as exc:
        return _err(f"Connection error: {exc}")
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


def _err(msg: str) -> dict:
    return {
        "is_up": False,
        "status_code": None,
        "response_time_ms": None,
        "redirect_chain": [],
        "final_url": None,
        "server": "",
        "content_length": 0,
        "error": msg,
    }
