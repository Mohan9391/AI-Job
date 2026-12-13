"""IMAP inbox monitor: classify replies as positive / bounce / auto-reply."""
import email
import imaplib
import logging
from datetime import datetime, timedelta
from email.header import decode_header
from email.utils import parseaddr

import config
from database import db_manager as db

log = logging.getLogger(__name__)
BOUNCE = ("mailer-daemon", "postmaster", "delivery status", "undeliverable", "delivery failure", "returned mail")
AUTO = ("automatic reply", "auto-reply", "autoreply", "out of office", "out-of-office", "auto reply")


def classify_reply(sender: str, subject: str, body: str) -> str:
    blob = f"{sender} {subject} {body[:500]}".lower()
    if any(k in blob for k in BOUNCE):
        return "bounce"
    if any(k in blob for k in AUTO):
        return "auto-reply"
    return "positive"


def _decode(s) -> str:
    out = ""
    for part, enc in decode_header(s or ""):
        out += part.decode(enc or "utf-8", "ignore") if isinstance(part, bytes) else part
    return out


def check_inbox(days: int = 2) -> dict:
    """Returns {'positive': n, 'bounce': n, 'auto-reply': n, 'items': [...]}. Never raises."""
    res = {"positive": 0, "bounce": 0, "auto-reply": 0, "items": []}
    if not (config.GMAIL_ADDRESS and config.GMAIL_APP_PASSWORD):
        return res
    try:
        known = db.contacted_addresses()
        since = (datetime.now() - timedelta(days=days)).strftime("%d-%b-%Y")
        m = imaplib.IMAP4_SSL(config.IMAP_HOST)
        m.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
        m.select("INBOX", readonly=True)
        _, data = m.search(None, f'(SINCE "{since}")')
        for num in data[0].split()[-100:]:
            _, msgdata = m.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(msgdata[0][1])
            sender = parseaddr(msg.get("From", ""))[1].lower()
            subject = _decode(msg.get("Subject"))
            body = ""
            if msg.is_multipart():
                for p in msg.walk():
                    if p.get_content_type() == "text/plain":
                        body = p.get_payload(decode=True).decode("utf-8", "ignore"); break
            else:
                body = (msg.get_payload(decode=True) or b"").decode("utf-8", "ignore")
            kind = classify_reply(sender, subject, body)
            # a "positive" must come from someone we actually emailed
            if kind == "positive" and sender not in known:
                continue
            res[kind] += 1
            res["items"].append({"from": sender, "subject": subject, "class": kind})
        m.logout()
    except Exception as e:  # noqa: BLE001
        log.warning("Inbox check failed: %s", e)
    return res
