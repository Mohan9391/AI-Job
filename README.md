# Autonomous AI Job Application Agent

A multi-agent AI platform that scrapes job portals, scores listings with an LLM (Gemini), applies automatically
where supported, discovers HR emails, sends personalised cold emails, remembers past runs, and reports everything
on a Flask dashboard and a daily HTML email. Built with **LangGraph**, **SQLite**, **Playwright** and **Gmail SMTP/IMAP**.

> Academic final project (AI/ML batch). Use responsibly: always start with `--dry-run`, keep send limits low,
> and respect each portal's Terms of Service.

## Features (mapped to the assignment)

| # | Feature | Where |
|---|---------|-------|
| F1 | Multi-portal scraper (RemoteOK API, WeWorkRemotely RSS, Internshala HTML, Naukri via Playwright, Tavily bonus) | `scrapers/` |
| F2 | SHA-256 dedup, blacklist/whitelist, senior-role exclusion (all configurable) | `agent/nodes/filter_node.py` |
| F3 | One batched Gemini prompt -> JSON scores 0-10, backoff on 429, heuristic fallback | `agent/nodes/score_node.py`, `tools/llm_client.py` |
| F4 | Playwright auto-apply, routing of unsupported portals to email, status tracking, duplicate protection | `agent/nodes/apply_node.py` |
| F5 | HR email waterfall (cache -> Apollo -> pattern -> MX), LLM emails, PDF attachment, SMTP SSL 465, IMAP reply classifier, HR drip from CSV/PDF | `tools/`, `agent/nodes/email_node.py`, `hr_drip_node.py` |
| F6 | SQLite memory + API cache + memory pruning | `database/db_manager.py`, `save_memory_node.py` |
| F7 | APScheduler, `--dry-run`, `--run-now`, daily rotating logs | `main.py`, `tools/logger_setup.py` |
| F8 | Flask dashboard (Overview, Jobs, Emails, Logs), REST API, Chart.js trend, dark mode | `dashboard/` |
| F9 | Daily HTML report (+ trend bars, reply summary) emailed to you | `agent/nodes/report_node.py` |
| Bonus | GitHub Actions workflow, Tavily channel, stealth option, reply classification, drip campaign, pruning | `.github/workflows/` |

## Architecture

```
START -> load_memory -> scrape -> filter --(new jobs?)--> score --(jobs to apply?)--> apply -> email -> hr_drip
                                      \--(none)-----------------------------------------------^
hr_drip -> save_memory -> report -> END
```

* Every node reads/writes one typed `AgentState` (`agent/state.py`).
* Every node is wrapped by `safe_node`, so one failure is logged and recorded in `state["errors"]`; the pipeline continues.
* Conditional edges: no new jobs -> skip straight to HR drip; no jobs above threshold -> skip apply/email.

## Project structure

```
job_agent/
├── main.py                      # CLI + APScheduler + Flask server
├── config.py                    # all settings, read from .env
├── user_profile.json            # YOUR candidate profile (edit this)
├── requirements.txt
├── .env.template                # copy to .env
├── .gitignore
├── README.md
├── agent/
│   ├── graph.py                 # LangGraph wiring + conditional routing
│   ├── state.py                 # AgentState TypedDict
│   └── nodes/                   # load_memory, scrape, filter, score, apply, email, hr_drip, save_memory, report
├── scrapers/                    # remoteok, weworkremotely, internshala, naukri (Playwright), tavily
├── tools/                       # llm_client, email_finder, email_sender, inbox_monitor, contact_loader, logger_setup
├── database/db_manager.py       # every SQL statement lives here
├── dashboard/                   # Flask app + templates (Overview, Jobs, Emails, Logs)
├── data/                        # hr_contacts.csv (sample), resume.pdf (YOU add), job_agent.db (auto-created)
├── logs/                        # daily rotating agent.log
├── reports/                     # daily HTML reports
├── tests/test_smoke.py
└── .github/workflows/daily_run.yml
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium          # only needed for Playwright scraping / auto-apply

cp .env.template .env                # then fill in your keys
```

1. Edit **`user_profile.json`** with your real details.
2. Put your resume at **`data/resume.pdf`** (attached to every email).
3. Replace the sample rows in **`data/hr_contacts.csv`** (columns: `name,email,company,designation`) with real contacts. A PDF table also works - set `HR_CONTACTS_PATH`.
4. Fill in `.env` (see below).

### Environment variables

| Variable | Purpose |
|----------|---------|
| `GEMINI_API_KEY` | Free key from aistudio.google.com |
| `GEMINI_MODEL` | Any current Gemini Flash model name (model names get retired - check AI Studio if you see a 404) |
| `GEMINI_MAX_RPM` | Keep at 12 on free tier |
| `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | Gmail + **App Password** (Google Account -> Security -> 2FA -> App passwords). Never your real password |
| `REPORT_EMAIL` | Where the daily report is sent |
| `APOLLO_API_KEY`, `TAVILY_API_KEY` | Optional |
| `SEARCH_KEYWORDS`, `ENABLED_SCRAPERS` | What to search / which portals to run |
| `BLACKLIST`, `WHITELIST`, `SENIOR_TERMS`, `MAX_YEARS_EXPERIENCE` | Filter rules |
| `MIN_SCORE`, `MAX_APPLY_PER_DAY` | Top-N selection |
| `SUPPORTED_APPLY_PORTALS` | Portals the Playwright applier may try; all others go to cold email |
| `DAILY_EMAIL_LIMIT`, `EMAIL_DELAY_MIN/MAX`, `DRIP_BATCH_SIZE` | Email safety limits |
| `SCHEDULE_TIME`, `TIMEZONE` | Daily run time (default 09:00 Asia/Kolkata) |

## Usage

```bash
python main.py --run-now --dry-run   # ALWAYS start here: full logic, nothing sent or applied
python main.py --run-now             # one live run
python main.py                       # daily scheduler + dashboard at http://localhost:5000
python main.py --dashboard-only      # just the dashboard
pytest -q                            # tests
```

Dry-run guarantees: no emails, no applications, no database writes for jobs/stats/memory. The HTML report is still saved to `reports/`,
and scores/emails are visible in the logs - useful for your test evidence and demo video.

## Test evidence checklist (for submission)

1. Run `python main.py --run-now --dry-run` and screenshot the terminal / `logs/agent.log` (scores appear as `score 8.5 | Title @ Company`).
2. Screenshot a generated cold email from the logs / Emails page (after a live run with a low limit).
3. Open `reports/report_<date>.html` for the rendered report.
4. Screenshot the dashboard pages.

## Known limitations (be upfront about these in your report)

* Portal HTML/CSS selectors (Internshala, Naukri) change often; each scraper is isolated and may need selector updates.
* Auto-apply is a generic best-effort flow. Pages requiring login, captchas or custom multi-step forms are marked `manual_required` and fall back to cold email.
* Pattern-generated HR emails (e.g. `hr@company.com`) are MX-validated only; the mailbox itself cannot be verified. Snov.io is not implemented (Apollo only).
* Reply classification is rule-based (bounce / auto-reply / positive).
* GitHub Actions runs are stateless; the workflow caches the SQLite file but a hosted server (Render/Railway/Fly.io) is more reliable.

## Security & ethics

* Never commit `.env`; it is in `.gitignore`. Rotate any key you accidentally expose.
* Do not send unsolicited bulk email. Keep `DAILY_EMAIL_LIMIT` low while testing.
* Cite any open-source code/references you use in this README and your technical report.
