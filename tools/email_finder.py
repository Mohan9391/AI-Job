"""HR email discovery waterfall: local cache -> Apollo API -> pattern generation -> MX validation."""
import json
import logging
import re
from urllib.parse import urlparse

import dns.resolver
import requests
from email_validator import validate_email, EmailNotValidError

import config
from database import db_manager as db

log = logging.getLogger(__name__)
_SUFFIX = r"\b(inc|llc|ltd|pvt|private|limited|llp|corp|corporation|technologies|technology|tech|solutions|labs|co)\b"


def valid_format(email: str) -> bool:
    try:
        validate_email(email, check_deliverability=False)
        return True
    except EmailNotValidError:
        return False


def has_mx(domain: str) -> bool:
    try:
        return len(dns.resolver.resolve(domain, "MX", lifetime=6)) > 0
    except Exception:  # noqa: BLE001
        return False


def email_has_mx(email: str) -> bool:
    return valid_format(email) and has_mx(email.split("@")[1])


def guess_domain(company: str):
    """Guess company domain from its name and keep the first candidate that has MX records."""
    name = re.sub(_SUFFIX, "", (company or "").lower())
    slug = re.sub(r"[^a-z0-9]", "", name)
    if not slug or slug == "unknown":
        return None
    for tld in (".com", ".in", ".io", ".ai", ".co"):
        if has_mx(slug + tld):
            return slug + tld
    return None


def _apollo(domain: str):
    if not config.APOLLO_API_KEY:
        return None
    key = f"apollo:{domain}"
    cached = db.cache_get(key)
    if cached:
        return json.loads(cached) or None
    try:
        r = requests.post("https://api.apollo.io/api/v1/mixed_people/search",
                          headers={"X-Api-Key": config.APOLLO_API_KEY, "Content-Type": "application/json"},
                          json={"q_organization_domains_list": [domain], "per_page": 5,
                                "person_titles": ["HR", "Recruiter", "Talent Acquisition", "Human Resources"]},
                          timeout=20)
        r.raise_for_status()
        for p in r.json().get("people", []):
            em = p.get("email")
            if em and "not_unlocked" not in em and valid_format(em):
                res = {"email": em, "name": p.get("name", "")}
                db.cache_set(key, json.dumps(res))
                return res
        db.cache_set(key, "null")
    except Exception as e:  # noqa: BLE001
        log.warning("Apollo lookup failed for %s: %s", domain, e)
    return None


def find_hr_email(company: str, job_url: str = ""):
    """Returns {email, name, source, domain} or None."""
    cached = db.get_hr_contact(company)
    if cached:
        return {"email": cached["hr_email"], "name": cached["hr_name"], "source": "cache",
                "domain": cached["company_domain"]}
    domain = guess_domain(company)
    if not domain:
        host = urlparse(job_url or "").netloc.lower()   # fall back to job-board host only for MX sanity
        log.info("No domain found for company '%s' (job host: %s)", company, host)
        return None
    found = _apollo(domain)                              # 1) API
    if found:
        db.save_hr_contact(company, domain, found["name"], found["email"], "apollo", 1)
        return {**found, "source": "apollo", "domain": domain}
    for local in config.HR_EMAIL_PATTERNS:               # 2) pattern  3) MX-validated (domain already MX-checked)
        email = f"{local}@{domain}"
        if valid_format(email):
            db.save_hr_contact(company, domain, "", email, "pattern", 0)
            return {"email": email, "name": "", "source": "pattern", "domain": domain}
    return None
