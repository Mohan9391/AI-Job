"""WeWorkRemotely RSS feeds (static XML -> requests + stdlib parser)."""
import re
import xml.etree.ElementTree as ET

from scrapers.base import http_get, make_job, polite_sleep

FEEDS = [
    "https://weworkremotely.com/categories/remote-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-data-jobs.rss",
]


def scrape() -> list:
    jobs = []
    for feed in FEEDS:
        root = ET.fromstring(http_get(feed).content)
        for it in root.iter("item"):
            raw = it.findtext("title", "")
            company, _, title = raw.partition(":")
            if not title:
                company, title = "Unknown", raw
            desc = re.sub(r"<[^>]+>", " ", it.findtext("description", ""))
            jobs.append(make_job(title, company, it.findtext("region", "Remote"),
                                 "weworkremotely", it.findtext("link"), desc))
        polite_sleep()
    return jobs
