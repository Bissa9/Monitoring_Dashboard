"""ICMP ping via Linux ping command (subprocess)."""
import platform
import re
import subprocess
from dataclasses import dataclass


@dataclass
class PingResult:
    host: str
    reachable: bool
    latency_ms: float | None
    packet_loss_pct: float | None
    raw_output: str


def ping_host(host: str, count: int = 3, timeout_sec: int = 5) -> PingResult:
    system = platform.system().lower()
    if system == "windows":
        cmd = ["ping", "-n", str(count), "-w", str(timeout_sec * 1000), host]
    else:
        cmd = ["ping", "-c", str(count), "-W", str(timeout_sec), host]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec * count + 5,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        reachable = proc.returncode == 0
        latency = _parse_latency(output, system)
        loss = _parse_packet_loss(output)
        return PingResult(host, reachable, latency, loss, output.strip())
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "") if hasattr(e, "stdout") else ""
        return PingResult(host, False, None, 100.0, out or "ping timed out")
    except FileNotFoundError:
        return PingResult(host, False, None, None, "ping command not found")


def _parse_latency(output: str, system: str) -> float | None:
    if system == "windows":
        m = re.search(r"Average\s*=\s*(\d+)ms", output, re.I)
        if m:
            return float(m.group(1))
    else:
        m = re.search(r"min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/", output)
        if m:
            return float(m.group(1))
        m = re.search(r"time[=<]([\d.]+)\s*ms", output)
        if m:
            return float(m.group(1))
    return None


def _parse_packet_loss(output: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*packet loss", output, re.I)
    if m:
        return float(m.group(1))
    m = re.search(r"\((\d+)% loss\)", output)
    if m:
        return float(m.group(1))
    return None
