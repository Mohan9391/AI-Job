"""Node 07: fixed daily batch of cold emails to the HR contact list (sequential, each contact once)."""
import logging

import config
from agent.nodes._common import safe_node, load_profile
from database import db_manager as db
from tools.contact_loader import load_contacts
from tools.email_finder import email_has_mx
from tools.email_sender import send_email, send_delay

log = logging.getLogger(__name__)


def drip_template(profile: dict, c: dict):
    who = c.get("name") or "there"
    subject = f"{profile.get('level', 'Fresher')} AI/ML candidate - {profile.get('name', '')}"
    body = (f"Hello {who},\n\nI'm {profile.get('name')}, a {profile.get('level')} with experience in "
            f"{', '.join(profile.get('skills', [])[:5])}. I'm exploring opportunities"
            f"{' at ' + c['company'] if c.get('company') else ''} and would appreciate being considered for any "
            f"suitable roles. My resume is attached; my portfolio: {profile.get('portfolio_url', '')}.\n\n"
            f"Thank you for your time.\n\nBest regards,\n{profile.get('name')}\n{profile.get('phone', '')}")
    return subject, body


@safe_node
def hr_drip(state):
    dry, profile = state.get("dry_run", False), load_profile()
    added = db.import_drip_contacts(load_contacts(config.HR_CSV_PATH))
    if added:
        log.info("Imported %d new drip contacts", added)
    room = max(config.DAILY_EMAIL_LIMIT - db.emails_sent_today() - state.get("total_emailed", 0), 0)
    batch = db.next_drip_batch(min(config.DRIP_BATCH_SIZE, room))
    count, first = 0, True
    for c in batch:
        if not email_has_mx(c["email"]):
            log.info("drip: invalid/no MX -> %s", c["email"])
            if not dry:
                db.mark_drip(c["email"], "invalid")
            continue
        subject, body = drip_template(profile, c)
        if not first:
            send_delay(dry)
        first = False
        ok, err = send_email(c["email"], subject, body, attach_resume=True, dry_run=dry)
        if not dry:
            db.log_email("drip", c["email"], subject, body, "sent" if ok else "failed", company=c.get("company"), error=err)
            db.mark_drip(c["email"], "sent" if ok else "failed")
        count += ok
    return {"drip_emails_sent": count}
