"""Background monitoring with APScheduler."""
import os

from apscheduler.schedulers.background import BackgroundScheduler

from db import add_log, add_metric, get_conn, init_db, utc_now
from monitors.alerts import load_alert_config_from_env, send_alert_email
from monitors.latency import measure_tcp_latency
from monitors.ping import ping_host
from monitors.uptime import check_http_uptime, check_tcp_uptime

_scheduler: BackgroundScheduler | None = None
_last_state: dict[int, bool] = {}


def _notify_down(device: dict, reason: str):
    subject = f"[ALERT] {device['name']} is DOWN"
    body = (
        f"Device: {device['name']}\n"
        f"Host: {device['host']}\n"
        f"Check: {device['check_type']}\n"
        f"Reason: {reason}\n"
    )
    result = send_alert_email(subject, body)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO alert_history (device_id, subject, body, sent_ok, created_at) VALUES (?, ?, ?, ?, ?)",
            (device["id"], subject, body, 1 if result.get("ok") else 0, utc_now()),
        )
    add_log(
        "alert" if result.get("ok") else "warning",
        "smtp",
        f"Alert for {device['name']}: {'sent' if result.get('ok') else result.get('error', 'failed')}",
        result,
    )


def run_device_check(device_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM devices WHERE id = ? AND enabled = 1", (device_id,)).fetchone()
    if not row:
        return

    device = dict(row)
    host = device["host"]
    check_type = device["check_type"]
    up = False
    payload: dict = {}

    try:
        if check_type == "ping":
            r = ping_host(host)
            up = r.reachable
            payload = {
                "reachable": r.reachable,
                "latency_ms": r.latency_ms,
                "packet_loss_pct": r.packet_loss_pct,
            }
            add_metric(device_id, "ping", host, payload)
            if not up:
                _notify_down(device, "Host unreachable (ping failed)")

        elif check_type == "latency":
            port = device.get("port") or 80
            r = measure_tcp_latency(host, port)
            up = r.success
            payload = {"latency_ms": r.latency_ms, "port": port, "error": r.error}
            add_metric(device_id, "latency", host, payload)
            if not up:
                _notify_down(device, r.error or "TCP connect failed")

        elif check_type == "http":
            url = device.get("url") or f"http://{host}"
            r = check_http_uptime(url)
            up = r.up
            payload = {
                "up": r.up,
                "response_time_ms": r.response_time_ms,
                "status_code": r.status_code,
                "error": r.error,
            }
            add_metric(device_id, "uptime", url, payload)
            if not up:
                _notify_down(device, r.error or f"HTTP check failed (status {r.status_code})")

        elif check_type == "tcp":
            port = device.get("port") or 443
            r = check_tcp_uptime(host, port)
            up = r.up
            payload = {"up": r.up, "response_time_ms": r.response_time_ms, "error": r.error}
            add_metric(device_id, "uptime", f"{host}:{port}", payload)
            if not up:
                _notify_down(device, r.error or "TCP port closed")

        prev = _last_state.get(device_id)
        if prev is True and up:
            add_log("info", "monitor", f"{device['name']} recovered", payload)
        elif prev is False and up:
            send_alert_email(
                f"[RECOVERY] {device['name']} is UP",
                f"Device {device['name']} ({host}) is reachable again.\n{payload}",
            )
        _last_state[device_id] = up

        add_log(
            "info" if up else "error",
            "monitor",
            f"{device['name']} check: {'UP' if up else 'DOWN'}",
            payload,
        )
    except Exception as e:
        add_log("error", "monitor", f"Check failed for {device['name']}: {e}", {"device_id": device_id})


def schedule_all_devices():
    with get_conn() as conn:
        devices = [dict(r) for r in conn.execute("SELECT * FROM devices WHERE enabled = 1").fetchall()]

    sched = get_scheduler()
    sched.remove_all_jobs()
    for d in devices:
        interval = max(15, int(d.get("interval_sec") or 60))
        sched.add_job(
            run_device_check,
            "interval",
            seconds=interval,
            args=[d["id"]],
            id=f"device-{d['id']}",
            replace_existing=True,
        )
    add_log("info", "scheduler", f"Scheduled {len(devices)} device(s)")


def get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler()
    return _scheduler


def start_scheduler():
    init_db()
    sched = get_scheduler()
    if not sched.running:
        sched.start()
    schedule_all_devices()
    if os.getenv("RUN_INITIAL_CHECKS", "true").lower() == "true":
        with get_conn() as conn:
            for row in conn.execute("SELECT id FROM devices WHERE enabled = 1"):
                run_device_check(row["id"])
