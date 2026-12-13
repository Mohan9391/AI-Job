"""Scraper registry. Add a new portal by dropping a module with scrape() and registering it here."""
from scrapers import (remoteok_scraper, weworkremotely_scraper, internshala_scraper,
                      naukri_scraper, tavily_scraper)

REGISTRY = {
    "remoteok": remoteok_scraper.scrape,
    "weworkremotely": weworkremotely_scraper.scrape,
    "internshala": internshala_scraper.scrape,
    "naukri": naukri_scraper.scrape,      # needs ENABLE_PLAYWRIGHT_SCRAPERS=true
    "tavily": tavily_scraper.scrape,      # needs TAVILY_API_KEY
}
