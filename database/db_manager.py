"""All SQLite operations live here (single source of truth for persistence)."""
import hashlib
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

import config

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_hash TEXT UNIQUE NOT NULL,
    job_url TEXT, job_title TEXT, company TEXT, location TEXT, portal TEXT,
    job_description TEXT,
    status TEXT DEFAULT 'new',
    applied_date TEXT, hr_email TEXT,
    email_sent INTEGER DEFAULT 0,
    relevance_score REAL DEFAULT 0,
    notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS hr_contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company TEXT, company_domain TEXT, hr_name TEXT, hr_email TEXT, source TEXT,
    verified INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(company_domain, hr_email)
);
CREATE TABLE IF NOT EXISTS daily_stats (
    date TEXT PRIMARY KEY,
    total_scraped INTEGER DEFAULT 0, total_new INTEGER DEFAULT 0,
    total_applied INTEGER DEFAULT 0, total_emailed INTEGER DEFAULT 0,
    total_failed INTEGER DEFAULT 0, run_time_seconds REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS drip_outreach (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL, name TEXT, company TEXT, designation TEXT,
    sent_date TEXT, status TEXT DEFAULT 'pending'
);
-- extra tables (assignment says "at minimum" four)
CREATE TABLE IF NOT EXISTS email_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sent_at TEXT DEFAULT CURRENT_TIMESTAMP,
    kind TEXT, to_email TEXT, subject TEXT, body TEXT,
    job_hash TEXT, company TEXT, status TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_date TEXT, summary TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS api_cache (
    key TEXT PRIMARY KEY, value TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_app_status ON applications(status);
CREATE INDEX IF NOT EXISTS idx_email_log_sent ON email_log(sent_at);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(config.DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def make_job_hash(url: str) -> str:
    """SHA-256 of the normalised URL, truncated to 16 hex chars."""
    norm = (url or "").strip().split("#")[0].rstrip("/")
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------------------ jobs
def job_exists(job_hash: str) -> bool:
    with get_conn() as c:
        return c.execute("SELECT 1 FROM applications WHERE job_hash=?", (job_hash,)).fetchone() is not None


def insert_job(job: dict) -> bool:
    """Insert a new job. Returns False if the hash already exists."""
    with get_conn() as c:
        cur = c.execute(
            """INSERT OR IGNORE INTO applications
               (job_hash, job_url, job_title, company, location, portal, job_description)
               VALUES (?,?,?,?,?,?,?)""",
            (job["job_hash"], job.get("url"), job.get("title"), job.get("company"),
             job.get("location"), job.get("portal"), (job.get("description") or "")[:4000]))
        return cur.rowcount > 0


def get_job(job_hash: str):
    with get_conn() as c:
        r = c.execute("SELECT * FROM applications WHERE job_hash=?", (job_hash,)).fetchone()
        return dict(r) if r else None


def update_score(job_hash: str, score: float, notes: str = "") -> None:
    with get_conn() as c:
        c.execute("UPDATE applications SET relevance_score=?, notes=? WHERE job_hash=?",
                  (score, notes, job_hash))


def update_status(job_hash: str, status: str, notes: str = None, hr_email: str = None) -> None:
    with get_conn() as c:
        c.execute("UPDATE applications SET status=? WHERE job_hash=?", (status, job_hash))
        if status == "applied":
            c.execute("UPDATE applications SET applied_date=? WHERE job_hash=?", (today(), job_hash))
        if status == "email_sent":
            c.execute("UPDATE applications SET email_sent=1, applied_date=? WHERE job_hash=?", (today(), job_hash))
        if notes is not None:
            c.execute("UPDATE applications SET notes=? WHERE job_hash=?", (notes, job_hash))
        if hr_email:
            c.execute("UPDATE applications SET hr_email=? WHERE job_hash=?", (hr_email, job_hash))


def already_actioned(job_hash: str) -> bool:
    """True when we've already applied / emailed for this job (duplicate protection)."""
    j = get_job(job_hash)
    return bool(j and j["status"] in ("applied", "email_sent"))


def get_jobs(limit: int = 200, status: str = None, portal: str = None) -> list:
    q, args = "SELECT * FROM applications WHERE 1=1", []
    if status:
        q += " AND status=?"; args.append(status)
    if portal:
        q += " AND portal=?"; args.append(portal)
    q += " ORDER BY id DESC LIMIT ?"; args.append(limit)
    with get_conn() as c:
        return [dict(r) for r in c.execute(q, args).fetchall()]


# ------------------------------------------------------------- hr contacts
def get_hr_contact(company: str):
    with get_conn() as c:
        r = c.execute("SELECT * FROM hr_contacts WHERE lower(company)=lower(?) ORDER BY verified DESC, id DESC LIMIT 1",
                      (company,)).fetchone()
        return dict(r) if r else None


def save_hr_contact(company, domain, name, email, source, verified=0) -> None:
    with get_conn() as c:
        c.execute("""INSERT OR IGNORE INTO hr_contacts
                     (company, company_domain, hr_name, hr_email, source, verified) VALUES (?,?,?,?,?,?)""",
                  (company, domain, name, email, source, verified))


# ------------------------------------------------------------ daily stats
def add_daily_stats(date: str = None, **inc) -> None:
    """Accumulate counters for a day (multiple runs per day are summed)."""
    date = date or today()
    cols = ["total_scraped", "total_new", "total_applied", "total_emailed", "total_failed", "run_time_seconds"]
    with get_conn() as c:
        c.execute("INSERT OR IGNORE INTO daily_stats(date) VALUES (?)", (date,))
        for k, v in inc.items():
            if k in cols:
                c.execute(f"UPDATE daily_stats SET {k} = {k} + ? WHERE date=?", (v, date))


def get_daily_stats(days: int = 7) -> list:
    start = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    with get_conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM daily_stats WHERE date>=? ORDER BY date", (start,))]


def get_metrics() -> dict:
    with get_conn() as c:
        t = c.execute("SELECT * FROM daily_stats WHERE date=?", (today(),)).fetchone()
        a = c.execute("""SELECT COALESCE(SUM(total_scraped),0) s, COALESCE(SUM(total_new),0) n,
                         COALESCE(SUM(total_applied),0) a, COALESCE(SUM(total_emailed),0) e,
                         COALESCE(SUM(total_failed),0) f FROM daily_stats""").fetchone()
        drip = c.execute("SELECT COUNT(*) FROM drip_outreach WHERE status='sent'").fetchone()[0]
        pend = c.execute("SELECT COUNT(*) FROM drip_outreach WHERE status='pending'").fetchone()[0]
    t = dict(t) if t else {"total_scraped": 0, "total_new": 0, "total_applied": 0,
                           "total_emailed": 0, "total_failed": 0, "run_time_seconds": 0}
    a = dict(a)
    done = a["a"] + a["e"]
    rate = round(100 * done / (done + a["f"]), 1) if (done + a["f"]) else 0.0
    return {"today": t, "all_time": {"scraped": a["s"], "new": a["n"], "applied": a["a"],
                                     "emailed": a["e"], "failed": a["f"]},
            "success_rate": rate, "drip_sent": drip, "drip_pending": pend}


# --------------------------------------------------------------- email log
def log_email(kind, to_email, subject, body, status, job_hash=None, company=None, error=None) -> None:
    with get_conn() as c:
        c.execute("""INSERT INTO email_log(kind,to_email,subject,body,job_hash,company,status,error)
                     VALUES (?,?,?,?,?,?,?,?)""",
                  (kind, to_email, subject, body, job_hash, company, status, error))


def emails_sent_today() -> int:
    with get_conn() as c:
        return c.execute("SELECT COUNT(*) FROM email_log WHERE status='sent' AND date(sent_at,'localtime')=?",
                         (today(),)).fetchone()[0]


def get_emails(limit: int = 200) -> list:
    with get_conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM email_log ORDER BY id DESC LIMIT ?", (limit,))]


def contacted_addresses() -> set:
    with get_conn() as c:
        return {r[0].lower() for r in c.execute(
            "SELECT DISTINCT to_email FROM email_log WHERE status='sent' AND to_email IS NOT NULL")}


# -------------------------------------------------------------------- drip
def import_drip_contacts(contacts: list) -> int:
    """INSERT OR IGNORE keeps each contact unique -> emailed exactly once."""
    n = 0
    with get_conn() as c:
        for r in contacts:
            cur = c.execute("""INSERT OR IGNORE INTO drip_outreach(email,name,company,designation)
                               VALUES (?,?,?,?)""",
                            (r["email"].lower(), r.get("name"), r.get("company"), r.get("designation")))
            n += cur.rowcount
    return n


def next_drip_batch(n: int) -> list:
    with get_conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM drip_outreach WHERE status='pending' ORDER BY id LIMIT ?", (n,))]


def mark_drip(email: str, status: str) -> None:
    with get_conn() as c:
        c.execute("UPDATE drip_outreach SET status=?, sent_date=? WHERE email=?", (status, today(), email.lower()))


# ------------------------------------------------------------------ memory
def save_memory(summary: str) -> None:
    with get_conn() as c:
        c.execute("INSERT INTO memory(session_date, summary) VALUES (?,?)", (today(), summary))


def recent_memories(n: int = 5) -> list:
    with get_conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM memory ORDER BY id DESC LIMIT ?", (n,))][::-1]


def prune_memories(keep_days: int) -> int:
    cutoff = (datetime.now() - timedelta(days=keep_days)).strftime("%Y-%m-%d")
    with get_conn() as c:
        return c.execute("DELETE FROM memory WHERE session_date < ?", (cutoff,)).rowcount


# ------------------------------------------------------------------- cache
def cache_get(key: str, max_age_hours: int = None):
    max_age_hours = max_age_hours or config.API_CACHE_HOURS
    with get_conn() as c:
        r = c.execute("SELECT value, created_at FROM api_cache WHERE key=?", (key,)).fetchone()
    if not r:
        return None
    age = datetime.utcnow() - datetime.strptime(r["created_at"], "%Y-%m-%d %H:%M:%S")
    return r["value"] if age < timedelta(hours=max_age_hours) else None


def cache_set(key: str, value: str) -> None:
    with get_conn() as c:
        c.execute("INSERT OR REPLACE INTO api_cache(key,value,created_at) VALUES (?,?,datetime('now'))", (key, value))
