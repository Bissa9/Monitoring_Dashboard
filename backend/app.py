"""Flask API for DevOps monitoring dashboard."""
import json
import os
from dataclasses import asdict

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

import db
from db import add_log, get_conn, init_db, row_to_dict, utc_now
from monitors.alerts import load_alert_config_from_env, send_alert_email
from monitors.latency import measure_tcp_latency
from monitors.ping import ping_host
from monitors.port_scanner import scan_ports
from monitors.uptime import check_http_uptime, check_tcp_uptime
from scheduler import schedule_all_devices, start_scheduler

from pathlib import Path

# Load project root .env when running from backend/
_env_root = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_root)
load_dotenv()

app = Flask(__name__)
CORS(app, origins=os.getenv("CORS_ORIGINS", "*").split(","))


@app.before_request
def _init():
    if not getattr(app, "_db_ready", False):
        init_db()
        app._db_ready = True


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "service": "devops-monitor"})


# --- Devices ---


@app.route("/api/devices", methods=["GET"])
def list_devices():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM devices ORDER BY id").fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/devices", methods=["POST"])
def create_device():
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    host = data.get("host", "").strip()
    check_type = data.get("check_type", "ping")
    if not name or not host:
        return jsonify({"error": "name and host required"}), 400

    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO devices (name, host, check_type, port, url, interval_sec, enabled, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                name,
                host,
                check_type,
                data.get("port"),
                data.get("url"),
                int(data.get("interval_sec", 60)),
                1 if data.get("enabled", True) else 0,
                utc_now(),
            ),
        )
        device_id = cur.lastrowid

    add_log("info", "api", f"Device added: {name}", {"host": host})
    schedule_all_devices()
    return jsonify({"id": device_id, "message": "created"}), 201


@app.route("/api/devices/<int:device_id>", methods=["DELETE"])
def delete_device(device_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))
    schedule_all_devices()
    return jsonify({"message": "deleted"})


# --- On-demand checks ---


@app.route("/api/check/ping", methods=["POST"])
def api_ping():
    data = request.get_json() or {}
    host = (data.get("host") or "").strip()
    if not host:
        return jsonify({"error": "host required"}), 400
    r = ping_host(host, count=int(data.get("count", 3)))
    result = asdict(r)
    add_log("info", "ping", f"Ping {host}: {'OK' if r.reachable else 'FAIL'}", result)
    add_metric(None, "ping", host, result)
    return jsonify(result)


@app.route("/api/check/latency", methods=["POST"])
def api_latency():
    data = request.get_json() or {}
    host = (data.get("host") or "").strip()
    port = int(data.get("port", 80))
    if not host:
        return jsonify({"error": "host required"}), 400
    r = measure_tcp_latency(host, port, samples=int(data.get("samples", 3)))
    result = asdict(r)
    add_metric(None, "latency", host, result)
    return jsonify(result)


@app.route("/api/check/uptime", methods=["POST"])
def api_uptime():
    data = request.get_json() or {}
    check_type = data.get("type", "http")
    if check_type == "http":
        url = (data.get("url") or data.get("host") or "").strip()
        if not url:
            return jsonify({"error": "url required"}), 400
        if not url.startswith("http"):
            url = f"http://{url}"
        r = check_http_uptime(url)
    else:
        host = (data.get("host") or "").strip()
        port = int(data.get("port", 443))
        if not host:
            return jsonify({"error": "host required"}), 400
        r = check_tcp_uptime(host, port)
    result = asdict(r)
    add_metric(None, "uptime", r.target, result)
    return jsonify(result)


@app.route("/api/check/portscan", methods=["POST"])
def api_portscan():
    data = request.get_json() or {}
    host = (data.get("host") or "").strip()
    if not host:
        return jsonify({"error": "host required"}), 400
    ports = data.get("ports")
    if ports:
        ports = [int(p) for p in ports]
    results = [asdict(r) for r in scan_ports(host, ports)]
    open_ports = [r for r in results if r["open"]]
    add_log("info", "portscan", f"Scan {host}: {len(open_ports)} open port(s)", {"open": open_ports})
    return jsonify({"host": host, "results": results, "open_count": len(open_ports)})


def add_metric(device_id, metric_type, host, value):
    db.add_metric(device_id, metric_type, host, value)


# --- Metrics & logs ---


@app.route("/api/metrics")
def list_metrics():
    limit = min(int(request.args.get("limit", 100)), 500)
    device_id = request.args.get("device_id")
    with get_conn() as conn:
        if device_id:
            rows = conn.execute(
                "SELECT * FROM metrics WHERE device_id = ? ORDER BY id DESC LIMIT ?",
                (device_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM metrics ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        if isinstance(d.get("value"), str):
            d["value"] = json.loads(d["value"])
        out.append(d)
    return jsonify(out)


@app.route("/api/logs")
def list_logs():
    limit = min(int(request.args.get("limit", 200)), 1000)
    level = request.args.get("level")
    with get_conn() as conn:
        if level:
            rows = conn.execute(
                "SELECT * FROM logs WHERE level = ? ORDER BY id DESC LIMIT ?",
                (level, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
    return jsonify([row_to_dict(r) for r in rows])


@app.route("/api/dashboard")
def dashboard_summary():
    with get_conn() as conn:
        device_count = conn.execute("SELECT COUNT(*) FROM devices WHERE enabled = 1").fetchone()[0]
        log_count = conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
        recent_errors = conn.execute(
            "SELECT COUNT(*) FROM logs WHERE level = 'error' AND created_at > datetime('now', '-1 hour')"
        ).fetchone()[0]
        recent_metrics = conn.execute(
            "SELECT * FROM metrics ORDER BY id DESC LIMIT 20"
        ).fetchall()
        recent_logs = conn.execute(
            "SELECT * FROM logs ORDER BY id DESC LIMIT 15"
        ).fetchall()
        alerts = conn.execute(
            "SELECT * FROM alert_history ORDER BY id DESC LIMIT 10"
        ).fetchall()

    metrics = []
    for r in recent_metrics:
        d = row_to_dict(r)
        if d.get("value") and isinstance(d["value"], str):
            d["value"] = json.loads(d["value"])
        metrics.append(d)

    smtp_configured = load_alert_config_from_env() is not None

    return jsonify({
        "devices_monitored": device_count,
        "total_logs": log_count,
        "errors_last_hour": recent_errors,
        "smtp_configured": smtp_configured,
        "recent_metrics": metrics,
        "recent_logs": [row_to_dict(r) for r in recent_logs],
        "recent_alerts": [dict(r) for r in alerts],
    })


# --- Alerts ---


@app.route("/api/alerts/test", methods=["POST"])
def test_alert():
    data = request.get_json() or {}
    subject = data.get("subject", "[TEST] DevOps Monitor Alert")
    body = data.get("body", "This is a test alert from your monitoring dashboard.")
    result = send_alert_email(subject, body)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO alert_history (device_id, subject, body, sent_ok, created_at) VALUES (NULL, ?, ?, ?, ?)",
            (subject, body, 1 if result.get("ok") else 0, utc_now()),
        )
    return jsonify(result)


@app.route("/api/alerts/history")
def alert_history():
    limit = min(int(request.args.get("limit", 50)), 200)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM alert_history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/scheduler/reschedule", methods=["POST"])
def reschedule():
    schedule_all_devices()
    return jsonify({"message": "scheduler updated"})


if __name__ == "__main__":
    start_scheduler()
    port = int(os.getenv("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
