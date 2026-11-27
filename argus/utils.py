"""Helpers for extracting hostnames, building scan URLs, and validating target IPs."""
import ipaddress
import socket
from urllib.parse import urlparse

from argus.config import settings
from argus.models import Target


def extract_hostname_from_value(target_type: str, value: str) -> str:
    """Return the bare hostname/IP from a target_type and value."""
    if target_type == "url":
        parsed = urlparse(value)
        return (parsed.hostname or value).strip()
    return value.strip()


def extract_hostname(target: Target) -> str:
    """Return the bare hostname/IP suitable for socket-level operations."""
    return extract_hostname_from_value(target.target_type, target.value)


def _is_disallowed_ip(ip_str: str) -> bool:
    """Return True if *ip_str* is loopback, link-local, private, reserved, multicast, or unspecified."""
    addr = ipaddress.ip_address(ip_str)
    return (
        addr.is_loopback
        or addr.is_link_local
        or addr.is_private
        or addr.is_reserved
        or addr.is_multicast
        or addr.is_unspecified
    )


def validate_target_network(target_type: str, value: str) -> None:
    """
    Resolve *value* (or parse it if an IP) and reject loopback, link-local,
    and private IP addresses unless settings.ALLOW_PRIVATE_TARGETS is True.
    Raises ValueError with a descriptive message if blocked.
    """
    if settings.ALLOW_PRIVATE_TARGETS:
        return

    hostname = extract_hostname_from_value(target_type, value)
    if not hostname:
        raise ValueError("Target hostname cannot be empty.")

    # Direct IP literal check
    try:
        ip_obj = ipaddress.ip_address(hostname)
        if _is_disallowed_ip(str(ip_obj)):
            raise ValueError(
                f"Target IP '{hostname}' is a private, loopback, or link-local address "
                "(set ALLOW_PRIVATE_TARGETS=true to override)."
            )
        return
    except ValueError as exc:
        # If it was our own disallowed-IP error, re-raise it
        if "ALLOW_PRIVATE_TARGETS" in str(exc):
            raise

    # Hostname: resolve via DNS/OS resolver first
    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{hostname}': {exc}") from exc

    resolved_ips = {info[4][0] for info in addr_info if info[4]}
    for ip_str in resolved_ips:
        # Strip IPv6 zone ID if present (e.g. fe80::1%eth0)
        clean_ip = ip_str.split("%", 1)[0]
        if _is_disallowed_ip(clean_ip):
            raise ValueError(
                f"Target '{hostname}' resolves to private/loopback/link-local IP '{clean_ip}' "
                "(set ALLOW_PRIVATE_TARGETS=true to override)."
            )


def get_scan_url(target: Target) -> str:
    """Build the HTTP(S) URL to use for HTTP scanning."""
    if target.target_type == "url":
        return target.value
    if target.target_type == "domain":
        return f"https://{target.value.strip()}"
    # ip
    return f"http://{target.value.strip()}"


def should_scan_ssl(target: Target) -> bool:
    """Return True when the target should receive an SSL certificate check."""
    if target.target_type == "ip":
        return False
    if target.target_type == "url":
        return target.value.startswith("https://")
    return True  # domain — always try port 443


def should_scan_dns(target: Target) -> bool:
    """Return True when the target should receive a DNS lookup."""
    if target.target_type == "ip":
        return False
    if target.target_type == "url":
        hostname = extract_hostname(target)
        try:
            ipaddress.ip_address(hostname)
            return False  # host part is a bare IP
        except ValueError:
            return True
    return True  # domain
