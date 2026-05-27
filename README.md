# DevOps Monitor Dashboard

Network and server monitoring with **Python (Flask)**, **React**, **Docker**, **Linux ping**, **socket programming**, and **SMTP email alerts**.

## Features

| Feature | Implementation |
|--------|----------------|
| Ping devices/IPs | `subprocess` + Linux/macOS `ping` (ICMP) |
| Monitor latency | TCP socket connect timing (`socket`) |
| Server uptime | HTTP (`urllib`) and TCP port checks |
| Port scanning | Concurrent TCP `connect_ex` (common ports) |
| Logs & dashboard | SQLite + REST API + React UI |
| Email alerts | Python `smtplib` on device down / recovery |

## Quick start (Docker)

```bash
cp .env.example .env
# Edit .env with your SMTP settings (optional for alerts)

docker compose up --build
```

- **Dashboard:** http://localhost:3000  
- **API:** http://localhost:5001/api/health  

Ping inside Docker requires `NET_RAW` (already set in `docker-compose.yml`).

## Local development

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env
python app.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 — Vite proxies `/api` to port 5001.

> **macOS:** Port 5000 is often used by AirPlay Receiver. This project defaults to **5001** to avoid that conflict.

## API overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/dashboard` | Summary stats, recent metrics/logs |
| GET/POST | `/api/devices` | Scheduled monitors |
| POST | `/api/check/ping` | `{ "host": "8.8.8.8" }` |
| POST | `/api/check/latency` | `{ "host": "...", "port": 80 }` |
| POST | `/api/check/uptime` | `{ "type": "http", "url": "..." }` or TCP |
| POST | `/api/check/portscan` | `{ "host": "..." }` |
| GET | `/api/logs` | Activity log |
| POST | `/api/alerts/test` | Send test SMTP email |

## Project layout

```
DashboardN/
├── backend/
│   ├── app.py              # Flask REST API
│   ├── wsgi.py             # Docker entry + scheduler
│   ├── db.py               # SQLite
│   ├── scheduler.py        # APScheduler background checks
│   └── monitors/
│       ├── ping.py
│       ├── latency.py
│       ├── uptime.py
│       ├── port_scanner.py
│       └── alerts.py       # SMTP
├── frontend/               # React + Vite
├── docker-compose.yml
└── .env.example
```

## SMTP (Gmail example)

1. Enable 2FA on your Google account.  
2. Create an [App Password](https://myaccount.google.com/apppasswords).  
3. Set in `.env`:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx
ALERT_TO_EMAILS=you@gmail.com
```

## Security note

Port scanning and monitoring should only be used on **networks and hosts you own or are authorized to test**.
