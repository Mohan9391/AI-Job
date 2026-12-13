"""Node 08: persist today's summary + counters; prune old memories."""
import logging

import config
from agent.nodes._common import safe_node
from database import db_manager as db

log = logging.getLogger(__name__)


@safe_node
def save_memory(state):
    dry = state.get("dry_run", False)
    summary = (f"{'[DRY-RUN] ' if dry else ''}scraped={state.get('total_scraped', 0)}, new={state.get('total_new', 0)}, "
               f"applied={state.get('total_applied', 0)}, emailed={state.get('total_emailed', 0)}, "
               f"drip={state.get('drip_emails_sent', 0)}, failed={state.get('total_failed', 0)}, "
               f"errors={len(state.get('errors', []))}")
    if dry:
        log.info("[DRY-RUN] memory not persisted: %s", summary)
        return {}
    db.save_memory(summary)
    db.add_daily_stats(total_scraped=state.get("total_scraped", 0), total_new=state.get("total_new", 0),
                       total_applied=state.get("total_applied", 0),
                       total_emailed=state.get("total_emailed", 0) + state.get("drip_emails_sent", 0),
                       total_failed=state.get("total_failed", 0))
    pruned = db.prune_memories(config.MEMORY_KEEP_DAYS)
    if pruned:
        log.info("Pruned %d old memories", pruned)
    return {}
