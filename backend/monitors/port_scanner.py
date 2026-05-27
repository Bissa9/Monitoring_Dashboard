"""TCP port scanning via socket connect."""
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass


@dataclass
class PortScanResult:
    host: str
    port: int
    open: bool
    service_hint: str | None = None


COMMON_PORTS = {
    21: "ftp",
    22: "ssh",
    25: "smtp",
    53: "dns",
    80: "http",
    110: "pop3",
    143: "imap",
    443: "https",
    3306: "mysql",
    5432: "postgres",
    6379: "redis",
    8080: "http-alt",
    8443: "https-alt",
}


def scan_port(host: str, port: int, timeout_sec: float = 1.0) -> PortScanResult:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout_sec)
    try:
        result = sock.connect_ex((host, port))
        open_port = result == 0
        hint = COMMON_PORTS.get(port) if open_port else None
        return PortScanResult(host, port, open_port, hint)
    except OSError:
        return PortScanResult(host, port, False)
    finally:
        sock.close()


def scan_ports(
    host: str,
    ports: list[int] | None = None,
    timeout_sec: float = 1.0,
    max_workers: int = 50,
) -> list[PortScanResult]:
    if ports is None:
        ports = list(COMMON_PORTS.keys())

    results: list[PortScanResult] = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(scan_port, host, p, timeout_sec): p for p in ports
        }
        for future in as_completed(futures):
            results.append(future.result())

    return sorted(results, key=lambda r: r.port)
