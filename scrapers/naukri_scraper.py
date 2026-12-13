"""Naukri via Playwright (JS-heavy page). Enabled only with ENABLE_PLAYWRIGHT_SCRAPERS=true.
Respect each portal's Terms of Service - use for demonstration at small scale only."""
import logging

from scrapers.base import make_job, polite_sleep
import config

log = logging.getLogger(__name__)


def scrape() -> list:
    from playwright.sync_api import sync_playwright
    jobs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=config.HEADLESS)
        page = browser.new_context(user_agent=config.USER_AGENT).new_page()
        if config.USE_STEALTH:
            try:
                from playwright_stealth import stealth_sync
                stealth_sync(page)
            except Exception as e:  # noqa: BLE001
                log.warning("stealth unavailable: %s", e)
        for kw in config.SEARCH_KEYWORDS[:2]:
            page.goto(f"https://www.naukri.com/{kw.replace(' ', '-')}-jobs", timeout=45000)
            page.wait_for_timeout(3000)
            for card in page.locator("div.srp-jobtuple-wrapper").all()[:20]:
                a = card.locator("a.title").first
                if a.count() == 0:
                    continue
                comp = card.locator("a.comp-name").first
                loc = card.locator(".locWdth").first
                jobs.append(make_job(a.inner_text(), comp.inner_text() if comp.count() else "",
                                     loc.inner_text() if loc.count() else "", "naukri",
                                     a.get_attribute("href"), card.inner_text()[:500]))
            polite_sleep(2, 4)
        browser.close()
    return jobs
