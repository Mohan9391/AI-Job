"""Internshala (static HTML) -> requests + BeautifulSoup. CSS selectors may change over time."""
from bs4 import BeautifulSoup

from scrapers.base import http_get, make_job, polite_sleep
import config

BASE = "https://internshala.com"


def scrape() -> list:
    jobs = []
    for kw in config.SEARCH_KEYWORDS[:4]:
        slug = kw.replace(" ", "-")
        soup = BeautifulSoup(http_get(f"{BASE}/internships/keywords-{slug}/").text, "html.parser")
        for card in soup.select("div.individual_internship"):
            a = card.select_one("a.job-title-href") or card.select_one("h3 a")
            if not a or not a.get("href"):
                continue
            company = card.select_one(".company-name")
            loc = card.select_one(".locations") or card.select_one(".row-1-item.locations")
            jobs.append(make_job(a.get_text(strip=True), company.get_text(strip=True) if company else "",
                                 loc.get_text(" ", strip=True) if loc else "", "internshala",
                                 BASE + a["href"], card.get_text(" ", strip=True)[:500]))
        polite_sleep()
    return jobs
