"""SMTP email alerts."""
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dataclasses import dataclass


@dataclass
class AlertConfig:
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    from_email: str
    to_emails: list[str]
    use_tls: bool = True


def load_alert_config_from_env() -> AlertConfig | None:
    host = os.getenv("SMTP_HOST", "")
    user = os.getenv("SMTP_USER", "")
    password = os.getenv("SMTP_PASSWORD", "")
    to_raw = os.getenv("ALERT_TO_EMAILS", "")
    if not host or not to_raw:
        return None
    return AlertConfig(
        smtp_host=host,
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_user=user,
        smtp_password=password,
        from_email=os.getenv("SMTP_FROM", user or "monitor@localhost"),
        to_emails=[e.strip() for e in to_raw.split(",") if e.strip()],
        use_tls=os.getenv("SMTP_USE_TLS", "true").lower() == "true",
    )


def send_alert_email(
    subject: str,
    body: str,
    config: AlertConfig | None = None,
) -> dict:
    config = config or load_alert_config_from_env()
    if not config:
        return {"ok": False, "error": "SMTP not configured (set SMTP_HOST, ALERT_TO_EMAILS)"}

    msg = MIMEMultipart()
    msg["From"] = config.from_email
    msg["To"] = ", ".join(config.to_emails)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    try:
        with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=15) as server:
            if config.use_tls:
                server.starttls()
            if config.smtp_user and config.smtp_password:
                server.login(config.smtp_user, config.smtp_password)
            server.sendmail(config.from_email, config.to_emails, msg.as_string())
        return {"ok": True, "sent_to": config.to_emails}
    except smtplib.SMTPException as e:
        return {"ok": False, "error": str(e)}
