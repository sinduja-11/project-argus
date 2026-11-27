"""DNS record lookup scanner."""
import dns.exception
import dns.resolver

from argus.config import settings

RECORD_TYPES = ["A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"]


def check_dns(hostname: str) -> dict:
    """
    Look up multiple DNS record types for *hostname*.

    Returns:
      {"hostname": ..., "records": {A: [...], MX: [...], ...}, "errors": {...}}
    """
    resolver = dns.resolver.Resolver()
    resolver.timeout = settings.DNS_TIMEOUT
    resolver.lifetime = settings.DNS_TIMEOUT

    records: dict[str, list[str]] = {}
    errors: dict[str, str] = {}

    for rtype in RECORD_TYPES:
        try:
            answers = resolver.resolve(hostname, rtype, raise_on_no_answer=False)
            records[rtype] = [str(r) for r in answers] if answers else []
        except dns.resolver.NXDOMAIN:
            errors["nxdomain"] = f"Domain '{hostname}' does not exist (NXDOMAIN)"
            records[rtype] = []
            break  # No point checking further record types
        except dns.resolver.NoAnswer:
            records[rtype] = []
        except dns.exception.Timeout:
            errors[rtype] = "DNS lookup timed out"
            records[rtype] = []
        except Exception as exc:  # noqa: BLE001
            errors[rtype] = str(exc)
            records[rtype] = []

    return {
        "hostname": hostname,
        "records": records,
        "errors": errors if errors else None,
    }
