"""Node 01: load previous-session context + stats from SQLite."""
from agent.nodes._common import safe_node
from database import db_manager as db


@safe_node
def load_memory(state):
    db.init_db()
    mems = db.recent_memories(5)
    m = db.get_metrics()
    ctx = "\n".join(f"[{x['session_date']}] {x['summary']}" for x in mems) or "No previous sessions."
    ctx += f"\nAll-time: {m['all_time']}. Emails sent today so far: {db.emails_sent_today()}."
    return {"memory_context": ctx}
