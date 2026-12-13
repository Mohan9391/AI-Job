"""RemoteOK public JSON API (no login, no browser)."""
import logging
import re

from scrapers.base import http_get, make_job
import config

log = logging.getLogger(__name__)


def scrape() -> list:
    data = http_get("https://remoteok.com/api").json()
    jobs = []
    for item in data:
        if not isinstance(item, dict) or "position" not in item:   # first element is a legal notice
            continue
        tags = " ".join(item.get("tags", []))
        text = f"{item.get('position','')} {tags}".lower()
        if config.SEARCH_KEYWORDS and not any(k in text for k in config.SEARCH_KEYWORDS):
            continue
        desc = re.sub(r"<[^>]+>", " ", item.get("description", ""))
        jobs.append(make_job(item.get("position"), item.get("company"), item.get("location") or "Remote",
                             "remoteok", item.get("url") or item.get("apply_url"), f"{tags}. {desc}"))
    return jobs
