"""Node 02: run every enabled scraper; each is isolated so one failure can't stop the run."""
import logging

import config
from agent.nodes._common import safe_node
from scrapers import REGISTRY

log = logging.getLogger(__name__)


@safe_node
def scrape(state):
    names = list(config.ENABLED_SCRAPERS)
    if config.ENABLE_PLAYWRIGHT_SCRAPERS and "naukri" not in names:
        names.append("naukri")
    if config.TAVILY_API_KEY and "tavily" not in names:
        names.append("tavily")
    raw, errors = [], list(state.get("errors", []))
    for name in names:
        fn = REGISTRY.get(name)
        if not fn:
            log.warning("Unknown scraper '%s' - skipped", name)
            continue
        try:
            jobs = fn()
            log.info("%s: %d jobs", name, len(jobs))
            raw.extend(jobs)
        except Exception as e:  # noqa: BLE001
            log.error("Scraper %s failed: %s", name, e)
            errors.append(f"scraper {name}: {e}")
    return {"raw_jobs": raw, "total_scraped": len(raw), "errors": errors}
