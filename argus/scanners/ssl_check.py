"""SSL certificate validity and expiry scanner."""
import socket
import ssl
from datetime import datetime, timezone

from argus.config import settings


def check_ssl(hostname: str, port: int = 443) -> dict:
    """
    Connect to *hostname*:*port* over TLS and inspect the certificate.

    Returns a dict with:
      is_valid, hostname, port, issuer, subject, expires_at, not_before,
      days_until_expiry, san, version, error, is_verification_error
    """
    context = ssl.create_default_context()
    timeout = settings.SSL_TIMEOUT
    try:
        with socket.create_connection((hostname, port), timeout=timeout) as raw:
            with context.wrap_socket(raw, server_hostname=hostname) as tls:
                cert = tls.getpeercert()

        # Parse dates
        expires_at = _parse_cert_date(cert.get("notAfter", ""))
        not_before = _parse_cert_date(cert.get("notBefore", ""))
        days_until = (expires_at - datetime.now(timezone.utc)).days if expires_at else None

        # Flatten issuer/subject tuples → dict
        issuer = {k: v for entry in cert.get("issuer", []) for k, v in entry}
        subject = {k: v for entry in cert.get("subject", []) for k, v in entry}

        return {
            "is_valid": True,
            "hostname": hostname,
            "port": port,
            "issuer": issuer,
            "subject": subject,
            "expires_at": expires_at.isoformat() if expires_at else None,
            "not_before": not_before.isoformat() if not_before else None,
            "days_until_expiry": days_until,
            "san": [v for t, v in cert.get("subjectAltName", []) if t == "DNS"],
            "version": cert.get("version"),
            "error": None,
            "is_verification_error": False,
        }
    except ssl.SSLCertVerificationError as exc:
        return _err(hostname, port, str(exc), is_verification_error=True)
    except ssl.SSLError as exc:
        return _err(hostname, port, str(exc))
    except socket.timeout:
        return _err(hostname, port, f"Connection to {hostname}:{port} timed out")
    except ConnectionRefusedError:
        return _err(hostname, port, f"Port {port} refused — HTTPS may not be available")
    except OSError as exc:
        return _err(hostname, port, str(exc))
    except Exception as exc:  # noqa: BLE001
        return _err(hostname, port, str(exc))


def _parse_cert_date(date_str: str) -> datetime | None:
    try:
        dt = datetime.strptime(date_str, "%b %d %H:%M:%S %Y %Z")
        return dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def _err(hostname: str, port: int, error: str, is_verification_error: bool = False) -> dict:
    return {
        "is_valid": False,
        "hostname": hostname,
        "port": port,
        "issuer": {},
        "subject": {},
        "expires_at": None,
        "not_before": None,
        "days_until_expiry": None,
        "san": [],
        "version": None,
        "error": error,
        "is_verification_error": is_verification_error,
    }
