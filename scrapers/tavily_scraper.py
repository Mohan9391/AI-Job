"""Bonus: Tavily AI search as an extra discovery channel. Results cached to protect quota."""
import json

from scrapers.base import make_job
from database import db_manager as db
import config


def scrape() -> list:
    if not config.TAVILY_API_KEY:
        return []
    jobs = []
    from tavily import TavilyClient
    client = TavilyClient(api_key=config.TAVILY_API_KEY)
    for kw in config.SEARCH_KEYWORDS[:2]:
        key = f"tavily:{db.today()}:{kw}"
        cached = db.cache_get(key)
        results = json.loads(cached) if cached else client.search(
            query=f"{kw} entry level fresher job opening apply", max_results=8).get("results", [])
        if not cached:
            db.cache_set(key, json.dumps(results))
        for r in results:
            jobs.append(make_job(r.get("title"), "", "", "tavily", r.get("url"), r.get("content", "")))
    return jobs
