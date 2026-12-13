"""Central configuration. Every value can be overridden through the .env file."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _csv(name: str, default: str = "") -> list:
    return [x.strip().lower() for x in os.getenv(name, default).split(",") if x.strip()]


def _int(name: str, default) -> int:
    return int(os.getenv(name, str(default)).split("#")[0].strip())


def _float(name: str, default) -> float:
    return float(os.getenv(name, str(default)).split("#")[0].strip())


def _bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).split("#")[0].strip().lower() in ("1", "true", "yes", "on")


def _str(name: str, default: str = "") -> str:
    return os.getenv(name, default).split("#")[0].strip()


# ---- Paths ----
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
REPORT_DIR = BASE_DIR / "reports"
for _d in (DATA_DIR, LOG_DIR, REPORT_DIR):
    _d.mkdir(exist_ok=True)
DB_PATH = Path(_str("DB_PATH", str(DATA_DIR / "job_agent.db")))
PROFILE_PATH = BASE_DIR / "user_profile.json"
RESUME_PATH = Path(_str("RESUME_PATH", str(DATA_DIR / "resume.pdf")))
HR_CSV_PATH = Path(_str("HR_CONTACTS_PATH", str(DATA_DIR / "hr_contacts.csv")))

# ---- LLM ----
GEMINI_API_KEY = _str("GEMINI_API_KEY")
GEMINI_MODEL = _str("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_MAX_RPM = _int("GEMINI_MAX_RPM", 12)

# ---- Email ----
GMAIL_ADDRESS = _str("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = _str("GMAIL_APP_PASSWORD")
REPORT_EMAIL = _str("REPORT_EMAIL") or GMAIL_ADDRESS
SMTP_HOST, SMTP_PORT = "smtp.gmail.com", 465
IMAP_HOST = "imap.gmail.com"
DAILY_EMAIL_LIMIT = _int("DAILY_EMAIL_LIMIT", 30)
EMAIL_DELAY_MIN = _int("EMAIL_DELAY_MIN", 15)
EMAIL_DELAY_MAX = _int("EMAIL_DELAY_MAX", 30)
DRIP_BATCH_SIZE = _int("DRIP_BATCH_SIZE", 10)

# ---- Optional APIs ----
APOLLO_API_KEY = _str("APOLLO_API_KEY")
TAVILY_API_KEY = _str("TAVILY_API_KEY")
HR_EMAIL_PATTERNS = ["hr", "careers", "jobs", "recruitment", "talent"]

# ---- Scraping ----
SEARCH_KEYWORDS = _csv("SEARCH_KEYWORDS", "python,machine learning,data science,ai engineer")
SEARCH_LOCATION = _csv("SEARCH_LOCATION", "india,remote")
ENABLED_SCRAPERS = _csv("ENABLED_SCRAPERS", "remoteok,weworkremotely,internshala")
ENABLE_PLAYWRIGHT_SCRAPERS = _bool("ENABLE_PLAYWRIGHT_SCRAPERS")
USE_STEALTH = _bool("USE_STEALTH")
HEADLESS = _bool("HEADLESS", "true")
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# ---- Filter rules ----
BLACKLIST = _csv("BLACKLIST", "java,php,wordpress,sales,bpo,telecaller,customer support,data entry,seo")
WHITELIST = _csv("WHITELIST", "python,machine learning,ml,ai,artificial intelligence,deep learning,nlp,"
                              "data science,data analyst,llm,generative ai,genai,computer vision")
SENIOR_TERMS = _csv("SENIOR_TERMS", "senior,sr,lead,director,vp,vice president,cto,principal,head of,manager,staff")
MAX_YEARS_EXPERIENCE = _int("MAX_YEARS_EXPERIENCE", 5)

# ---- Scoring / applying ----
MIN_SCORE = _float("MIN_SCORE", 6.0)
MAX_APPLY_PER_DAY = _int("MAX_APPLY_PER_DAY", 5)
MAX_JOBS_TO_SCORE = _int("MAX_JOBS_TO_SCORE", 60)
SUPPORTED_APPLY_PORTALS = _csv("SUPPORTED_APPLY_PORTALS", "internshala")
APPLY_DELAY_MIN = _int("APPLY_DELAY_MIN", 4)
APPLY_DELAY_MAX = _int("APPLY_DELAY_MAX", 9)

# ---- Scheduler / dashboard / memory ----
SCHEDULE_TIME = _str("SCHEDULE_TIME", "09:00")
TIMEZONE = _str("TIMEZONE", "Asia/Kolkata")
DASHBOARD_PORT = _int("DASHBOARD_PORT", 5000)
MEMORY_KEEP_DAYS = _int("MEMORY_KEEP_DAYS", 60)
API_CACHE_HOURS = _int("API_CACHE_HOURS", 24)
