"""Node 03: hash dedup + blacklist/whitelist + senior-role exclusion (all rules from config)."""
import logging
import re

import config
from agent.nodes._common import safe_node
from database import db_manager as db

log = logging.getLogger(__name__)


def _has_term(text: str, terms: list) -> bool:
    return any(re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", text) for t in terms)


def is_senior(title: str, desc: str) -> bool:
    if _has_term(title.lower(), config.SENIOR_TERMS):
        return True
    for m in re.finditer(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years|yrs|year)", f"{title} {desc}".lower()):
        if int(m.group(1)) >= config.MAX_YEARS_EXPERIENCE:
            return True
    return False


def passes_rules(job: dict) -> bool:
    title, desc = job.get("title", "").lower(), job.get("description", "").lower()
    if not job.get("url") or not title:
        return False
    if _has_term(title, config.BLACKLIST):          # blacklist: title only
        return False
    if config.WHITELIST and not _has_term(f"{title} {desc}", config.WHITELIST):
        return False
    return not is_senior(title, desc)


@safe_node
def filter_jobs(state):
    seen, new = set(), []
    for job in state.get("raw_jobs", []):
        h = db.make_job_hash(job.get("url", ""))
        if h in seen or db.job_exists(h):
            continue
        seen.add(h)
        if not passes_rules(job):
            continue
        job["job_hash"] = h
        # dry-run must not persist jobs, otherwise a later live run would treat them as already processed
        if state.get("dry_run") or db.insert_job(job):
            new.append(job)
    log.info("filter: %d scraped -> %d new relevant", len(state.get("raw_jobs", [])), len(new))
    return {"new_jobs": new, "total_new": len(new)}
