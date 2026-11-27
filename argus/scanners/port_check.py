"""Open-port scanner for a predefined list of common ports."""
import socket
from datetime import datetime

from argus.config import settings

COMMON_PORTS: list[int] = [
    21, 22, 23, 25, 53, 80, 110, 143, 443, 445,
    3306, 3389, 5432, 6379, 8080, 8443,
]

# Ports that warrant an elevated severity alert when found open
DANGEROUS_PORTS: frozenset[int] = frozenset({21, 23, 445, 3389})

PORT_SERVICES: dict[int, str] = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    80: "HTTP", 110: "POP3", 143: "IMAP", 443: "HTTPS", 445: "SMB",
    3306: "MySQL", 3389: "RDP", 5432: "PostgreSQL",
    6379: "Redis", 8080: "HTTP-Alt", 8443: "HTTPS-Alt",
}


def check_ports(host: str, ports: list[int] | None = None) -> dict:
    """
    Attempt a TCP connection to each port in *ports* on *host*.

    Returns:
      {"host": ..., "ports": [{port, state, service, is_dangerous}, ...],
       "open_count": N, "open_ports": [...], "scanned_at": ...}
    """
    if ports is None:
        ports = COMMON_PORTS

    timeout = settings.PORT_SCAN_TIMEOUT
    results = []

    for port in ports:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            rc = sock.connect_ex((host, port))
            state = "open" if rc == 0 else "closed"
        except (socket.timeout, OSError):
            state = "closed"
        finally:
            sock.close()

        results.append({
            "port": port,
            "state": state,
            "service": PORT_SERVICES.get(port, "unknown"),
            "is_dangerous": port in DANGEROUS_PORTS,
        })

    open_ports = [r["port"] for r in results if r["state"] == "open"]

    return {
        "host": host,
        "ports": results,
        "open_count": len(open_ports),
        "open_ports": open_ports,
        "scanned_at": datetime.now().isoformat(),
    }
