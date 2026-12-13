"""Node 09: read inbox (IMAP), build the HTML report, save it and email it."""
import logging
import time
from datetime import datetime

import config
from agent.nodes._common import safe_node
from database import db_manager as db
from tools.email_sender import send_email
from tools.inbox_monitor import check_inbox

log = logging.getLogger(__name__)


def _trend_html(rows: list) -> str:
    if not rows:
        return "<p>No history yet.</p>"
    mx = max([r["total_applied"] + r["total_emailed"] for r in rows] + [1])
    bars = "".join(
        f"<tr><td style='padding:2px 8px'>{r['date']}</td><td><div style='background:#4f46e5;height:12px;"
        f"width:{int(220 * (r['total_applied'] + r['total_emailed']) / mx)}px'></div></td>"
        f"<td style='padding-left:8px'>{r['total_applied'] + r['total_emailed']}</td></tr>" for r in rows)
    return f"<table>{bars}</table>"


def build_report(state: dict, duration: float, replies: dict) -> str:
    errs = state.get("errors", [])
    rows = [("Jobs scraped", state.get("total_scraped", 0)), ("New relevant jobs", state.get("total_new", 0)),
            ("Applied", state.get("total_applied", 0)), ("Cold emails sent", state.get("total_emailed", 0)),
            ("HR drip emails", state.get("drip_emails_sent", 0)), ("Failures", state.get("total_failed", 0)),
            ("Run duration", f"{duration:.0f}s")]
    top = "".join(f"<tr><td>{j['title']}</td><td>{j['company']}</td><td>{j['portal']}</td><td>{j['score']}</td></tr>"
                  for j in state.get("jobs_to_apply", []))
    table = "".join(f"<tr><td style='padding:4px 10px'>{k}</td><td><b>{v}</b></td></tr>" for k, v in rows)
    return f"""<html><body style="font-family:Arial,sans-serif;color:#222;max-width:680px">
<h2>Job Agent Daily Report {'(DRY-RUN)' if state.get('dry_run') else ''}</h2>
<p>{datetime.now().strftime('%A, %d %B %Y %H:%M')}</p>
<table border="0" cellspacing="0" style="background:#f4f4f8">{table}</table>
<h3>Top jobs today</h3>
<table border="1" cellpadding="4" cellspacing="0"><tr><th>Title</th><th>Company</th><th>Portal</th><th>Score</th></tr>{top or '<tr><td colspan=4>None</td></tr>'}</table>
<h3>Recruiter replies (last 2 days)</h3>
<p>Positive: <b>{replies.get('positive', 0)}</b> &nbsp; Bounce: <b>{replies.get('bounce', 0)}</b> &nbsp; Auto-reply: <b>{replies.get('auto-reply', 0)}</b></p>
<h3>7-day activity (applied + emailed)</h3>{_trend_html(db.get_daily_stats(7))}
<h3>Errors</h3><p>{'<br>'.join(errs) if errs else 'None'}</p></body></html>"""


@safe_node
def report(state):
    dry = state.get("dry_run", False)
    duration = time.time() - state.get("started_at", time.time())
    replies = check_inbox() if not dry else {"positive": 0, "bounce": 0, "auto-reply": 0}
    html = build_report(state, duration, replies)
    (config.REPORT_DIR / f"report_{db.today()}.html").write_text(html, encoding="utf-8")
    if not dry:
        db.add_daily_stats(run_time_seconds=duration)
        if config.REPORT_EMAIL:
            ok, err = send_email(config.REPORT_EMAIL, f"Job Agent Report - {db.today()}", html,
                                 attach_resume=False, html=True)
            log.info("Report email %s", "sent" if ok else f"failed: {err}")
    else:
        log.info("[DRY-RUN] report saved to reports/ (not emailed)")
    return {"report_html": html, "replies": replies}
