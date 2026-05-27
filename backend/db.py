"""SQLite persistence for devices, metrics, and logs."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "data", "monitor.db"))


def _ensure_dir():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


@contextmanager
def get_conn():
    _ensure_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                host TEXT NOT NULL,
                check_type TEXT NOT NULL DEFAULT 'ping',
                port INTEGER,
                url TEXT,
                interval_sec INTEGER NOT NULL DEFAULT 60,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id INTEGER,
                metric_type TEXT NOT NULL,
                host TEXT,
                value_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (device_id) REFERENCES devices(id)
            );

            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT NOT NULL DEFAULT 'info',
                source TEXT NOT NULL,
                message TEXT NOT NULL,
                details_json TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alert_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id INTEGER,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                sent_ok INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_metrics_device ON metrics(device_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_logs_created ON logs(created_at);
            """
        )


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_log(level: str, source: str, message: str, details: dict | None = None):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO logs (level, source, message, details_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (level, source, message, json.dumps(details) if details else None, utc_now()),
        )


def add_metric(device_id: int | None, metric_type: str, host: str, value: dict):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO metrics (device_id, metric_type, host, value_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (device_id, metric_type, host, json.dumps(value), utc_now()),
        )


def row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    if d.get("value_json"):
        try:
            d["value"] = json.loads(d["value_json"])
        except json.JSONDecodeError:
            d["value"] = d["value_json"]
    if d.get("details_json"):
        try:
            d["details"] = json.loads(d["details_json"])
        except json.JSONDecodeError:
            d["details"] = d["details_json"]
    return d
