"""HTTP/TCP uptime checks."""
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class UptimeResult:
    target: str
    check_type: str
    up: bool
    response_time_ms: float | None
    status_code: int | None
    checked_at: str
    error: str | None = None


def check_http_uptime(url: str, timeout_sec: float = 10.0) -> UptimeResult:
    checked_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "DevOpsMonitor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            elapsed = (time.perf_counter() - start) * 1000
            return UptimeResult(
                target=url,
                check_type="http",
                up=200 <= resp.status < 500,
                response_time_ms=round(elapsed, 2),
                status_code=resp.status,
                checked_at=checked_at,
            )
    except urllib.error.HTTPError as e:
        elapsed = (time.perf_counter() - start) * 1000
        return UptimeResult(
            target=url,
            check_type="http",
            up=e.code < 500,
            response_time_ms=round(elapsed, 2),
            status_code=e.code,
            checked_at=checked_at,
            error=str(e),
        )
    except Exception as e:
        return UptimeResult(
            target=url,
            check_type="http",
            up=False,
            response_time_ms=None,
            status_code=None,
            checked_at=checked_at,
            error=str(e),
        )


def check_tcp_uptime(host: str, port: int, timeout_sec: float = 5.0) -> UptimeResult:
    checked_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout_sec)
    try:
        sock.connect((host, port))
        elapsed = (time.perf_counter() - start) * 1000
        return UptimeResult(
            target=f"{host}:{port}",
            check_type="tcp",
            up=True,
            response_time_ms=round(elapsed, 2),
            status_code=None,
            checked_at=checked_at,
        )
    except OSError as e:
        return UptimeResult(
            target=f"{host}:{port}",
            check_type="tcp",
            up=False,
            response_time_ms=None,
            status_code=None,
            checked_at=checked_at,
            error=str(e),
        )
    finally:
        sock.close()
