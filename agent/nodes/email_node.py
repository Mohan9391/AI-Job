"""Node 06: discover HR emails, generate personalised cold emails (one batched LLM call), send via SMTP."""
import logging

import config
from agent.nodes._common import safe_node, load_profile
from database import db_manager as db
from tools import llm_client
from tools.email_finder import find_hr_email
from tools.email_sender import send_email, send_delay

log = logging.getLogger(__name__)


def build_prompt(profile: dict, jobs: list) -> str:
    items = "\n".join(f"[{i}] {j['title']} at {j['company']} ({j['portal']}): {j['description'][:250]}"
                      for i, j in enumerate(jobs))
    return (
        "Write short, warm, conversational cold emails (90-130 words each) from a job candidate to a recruiter.\n"
        f"Candidate: {profile.get('name')}, {profile.get('level')}. Skills: {', '.join(profile.get('skills', []))}. "
        f"Summary: {profile.get('summary')} Portfolio: {profile.get('portfolio_url')}\n"
        "Each email must reference the specific role and company, mention 1-2 relevant skills, say the resume is "
        "attached, and never sound generic or pushy.\n\nJOBS:\n" + items + "\n\n"
        'Return a JSON array: [{"id": <int>, "subject": "<subject>", "body": "<plain-text body, signed with the '
        'candidate name>"}].\nReturn ONLY valid JSON. No markdown, no explanation.')


def fallback_email(profile: dict, job: dict):
    subject = f"Application for {job['title']} - {profile.get('name', '')}"
    body = (f"Hello,\n\nI came across the {job['title']} opening at {job['company']} and I'm very interested. "
            f"I'm a {profile.get('level', 'recent graduate')} with skills in {', '.join(profile.get('skills', [])[:5])}. "
            f"My resume is attached, and my work is at {profile.get('portfolio_url', '')}.\n\n"
            f"I'd be glad to discuss how I can contribute.\n\nBest regards,\n{profile.get('name', '')}\n{profile.get('phone', '')}")
    return subject, body


@safe_node
def email(state):
    dry, profile = state.get("dry_run", False), load_profile()
    jobs = [j for j in state.get("jobs_for_email", []) if not db.already_actioned(j["job_hash"])]
    if not jobs:
        return {"emails_sent": [], "total_emailed": 0}
    drafts = {}
    try:
        for row in llm_client.generate_json(build_prompt(profile, jobs)):
            drafts[int(row["id"])] = (row["subject"], row["body"])
    except Exception as e:  # noqa: BLE001
        log.error("LLM email generation failed (%s) - using fallback template", e)
    sent, failed, first = [], 0, True
    for i, job in enumerate(jobs):
        if db.emails_sent_today() + len(sent if not dry else []) >= config.DAILY_EMAIL_LIMIT:
            log.warning("Daily email limit reached")
            break
        hr = find_hr_email(job["company"], job["url"])
        if not hr:
            db.update_status(job["job_hash"], "manual_required", "no HR email found")
            continue
        subject, body = drafts.get(i) or fallback_email(profile, job)
        if not first:
            send_delay(dry)
        first = False
        ok, err = send_email(hr["email"], subject, body, attach_resume=True, dry_run=dry)
        rec = {"job_hash": job["job_hash"], "company": job["company"], "to": hr["email"],
               "subject": subject, "body": body, "status": "dry_run" if dry else ("sent" if ok else "failed")}
        if not dry:
            db.log_email("job", hr["email"], subject, body, rec["status"], job["job_hash"], job["company"], err)
            db.update_status(job["job_hash"], "email_sent" if ok else "failed", err, hr["email"])
        failed += (not ok)
        sent.append(rec)
    n_ok = len([r for r in sent if r["status"] in ("sent", "dry_run")])
    return {"emails_sent": sent, "total_emailed": 0 if dry else n_ok,
            "total_failed": state.get("total_failed", 0) + failed}
