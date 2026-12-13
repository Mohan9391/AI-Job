"""Gmail SMTP-SSL (port 465) sender with PDF resume attachment (MIME multipart)."""
import logging
import random
import smtplib
import time
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import config

log = logging.getLogger(__name__)


def build_message(to: str, subject: str, body: str, attach_resume: bool = True, html: bool = False) -> MIMEMultipart:
    msg = MIMEMultipart()
    msg["From"], msg["To"], msg["Subject"] = config.GMAIL_ADDRESS, to, subject
    msg.attach(MIMEText(body, "html" if html else "plain", "utf-8"))
    if attach_resume:
        if not config.RESUME_PATH.exists():
            raise FileNotFoundError(f"Resume not found at {config.RESUME_PATH}")
        part = MIMEBase("application", "pdf")
        part.set_payload(config.RESUME_PATH.read_bytes())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f'attachment; filename="{config.RESUME_PATH.name}"')
        msg.attach(part)
    return msg


def send_email(to: str, subject: str, body: str, attach_resume: bool = True,
               html: bool = False, dry_run: bool = False):
    """Returns (ok, error). In dry-run nothing is sent."""
    if dry_run:
        log.info("[DRY-RUN] would send '%s' to %s", subject, to)
        return True, None
    if not (config.GMAIL_ADDRESS and config.GMAIL_APP_PASSWORD):
        return False, "Gmail credentials missing"
    try:
        msg = build_message(to, subject, body, attach_resume, html)
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as s:
            s.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
            s.send_message(msg)
        return True, None
    except Exception as e:  # noqa: BLE001
        log.error("SMTP send to %s failed: %s", to, e)
        return False, str(e)


def send_delay(dry_run: bool = False) -> None:
    if not dry_run:
        time.sleep(random.uniform(config.EMAIL_DELAY_MIN, config.EMAIL_DELAY_MAX))
