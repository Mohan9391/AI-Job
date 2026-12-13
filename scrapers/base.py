"""Common helpers for scrapers. Each scraper returns a list of dicts:
{title, company, location, portal, url, description}"""
import logging
import time
import random

import requests

import config

log = logging.getLogger(__name__)


def http_get(url: str, **kw) -> requests.Response:
    headers = {"User-Agent": config.USER_AGENT, **kw.pop("headers", {})}
    r = requests.get(url, headers=headers, timeout=25, **kw)
    r.raise_for_status()
    return r


def make_job(title, company, location, portal, url, description="") -> dict:
    return {"title": (title or "").strip(), "company": (company or "Unknown").strip(),
            "location": (location or "").strip(), "portal": portal,
            "url": (url or "").strip(), "description": (description or "").strip()}


def polite_sleep(a=1.0, b=2.5) -> None:
    time.sleep(random.uniform(a, b))
