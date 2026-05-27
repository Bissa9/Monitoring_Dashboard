"""TCP socket latency measurement (connect time in ms)."""
import socket
import time
from dataclasses import dataclass


@dataclass
class LatencyResult:
    host: str
    port: int
    latency_ms: float | None
    success: bool
    error: str | None = None


def measure_tcp_latency(
    host: str,
    port: int = 80,
    timeout_sec: float = 5.0,
    samples: int = 3,
) -> LatencyResult:
    latencies: list[float] = []
    last_error: str | None = None

    for _ in range(samples):
        start = time.perf_counter()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout_sec)
        try:
            sock.connect((host, port))
            elapsed_ms = (time.perf_counter() - start) * 1000
            latencies.append(elapsed_ms)
        except OSError as e:
            last_error = str(e)
        finally:
            sock.close()

    if latencies:
        avg = sum(latencies) / len(latencies)
        return LatencyResult(host, port, round(avg, 2), True)
    return LatencyResult(host, port, None, False, last_error)
