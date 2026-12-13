"""Node 05: Playwright auto-apply for supported portals; everything else is routed to cold email."""
import logging

import config
from agent.nodes._common import safe_node, load_profile, human_delay
from database import db_manager as db

log = logging.getLogger(__name__)
SUCCESS_TEXT = ("application submitted", "successfully applied", "thank you for applying",
                "application received", "applied successfully")
FIELD_MAP = {"name": "name", "email": "email", "phone": "phone", "mobile": "phone", "linkedin": "linkedin_url",
             "github": "github_url", "portfolio": "portfolio_url", "website": "portfolio_url"}


def _fill_fields(page, profile: dict) -> None:
    inputs = page.locator("input:visible, textarea:visible")
    for i in range(min(inputs.count(), 40)):
        el = inputs.nth(i)
        hint = " ".join(filter(None, [el.get_attribute("name"), el.get_attribute("placeholder"),
                                      el.get_attribute("aria-label"), el.get_attribute("id")])).lower()
        if (el.get_attribute("type") or "text") in ("file", "checkbox", "radio", "hidden", "submit"):
            continue
        for key, pkey in FIELD_MAP.items():
            if key in hint and profile.get(pkey):
                try:
                    el.fill(str(profile[pkey]))
                    human_delay(0.5, 1.5)
                except Exception:  # noqa: BLE001
                    pass
                break


def apply_playwright(job: dict, profile: dict):
    """Best-effort generic ATS flow. Returns (status, note)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=config.HEADLESS)
        page = browser.new_context(user_agent=config.USER_AGENT).new_page()
        if config.USE_STEALTH:
            try:
                from playwright_stealth import stealth_sync
                stealth_sync(page)
            except Exception:  # noqa: BLE001
                pass
        try:
            page.goto(job["url"], timeout=45000)
            human_delay()
            btn = page.locator("button:has-text('Apply'), a:has-text('Apply')").first
            if btn.count() == 0:
                return "manual_required", "no apply button found"
            btn.click()
            human_delay()
            if page.locator("input[type=password]:visible").count() > 0:
                return "manual_required", "login required"
            _fill_fields(page, profile)
            if config.RESUME_PATH.exists() and page.locator("input[type=file]").count() > 0:
                page.locator("input[type=file]").first.set_input_files(str(config.RESUME_PATH))
                human_delay(1, 3)
            submit = page.locator("button[type=submit], button:has-text('Submit')").first
            if submit.count() == 0:
                return "manual_required", "no submit button found"
            submit.click()
            human_delay(2, 4)
            body = page.inner_text("body").lower()
            if any(t in body for t in SUCCESS_TEXT):
                return "applied", "submitted via Playwright"
            return "manual_required", "submission could not be confirmed"
        finally:
            browser.close()


@safe_node
def apply(state):
    profile, dry = load_profile(), state.get("dry_run", False)
    results, email_queue, applied, failed = [], [], 0, 0
    for job in state.get("jobs_to_apply", []):
        h = job["job_hash"]
        if db.already_actioned(h):                       # strict duplicate protection
            log.info("skip (already actioned): %s", job["title"])
            continue
        if job["portal"].lower() in config.SUPPORTED_APPLY_PORTALS:
            if dry:
                results.append({"job_hash": h, "title": job["title"], "status": "dry_run", "note": "would apply"})
                continue
            try:
                status, note = apply_playwright(job, profile)
            except Exception as e:  # noqa: BLE001
                status, note = "failed", str(e)[:200]
            db.update_status(h, status, note)
            results.append({"job_hash": h, "title": job["title"], "status": status, "note": note})
            applied += status == "applied"
            failed += status == "failed"
            if status != "applied":
                email_queue.append(job)                  # fall back to cold email
        else:
            email_queue.append(job)                      # unsupported portal -> cold email channel
            results.append({"job_hash": h, "title": job["title"], "status": "route_email",
                            "note": "portal not supported for auto-apply"})
    return {"application_results": results, "jobs_for_email": email_queue,
            "total_applied": applied, "total_failed": failed}
