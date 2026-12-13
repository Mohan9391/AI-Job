"""Entry point: APScheduler + Flask dashboard + CLI.

  python main.py                      # scheduler (daily) + dashboard
  python main.py --run-now            # run pipeline once, now
  python main.py --run-now --dry-run  # full logic, nothing sent / applied
  python main.py --dashboard-only
"""
import argparse
import logging

import pytz
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

import config
from database import db_manager as db
from tools.logger_setup import setup_logging

log = logging.getLogger("main")


def run_job(dry_run: bool = False) -> None:
    from agent.graph import run_pipeline
    log.info("Pipeline started (dry_run=%s)", dry_run)
    try:
        final = run_pipeline(dry_run)
        log.info("Pipeline finished: scraped=%s new=%s applied=%s emailed=%s drip=%s",
                 final.get("total_scraped"), final.get("total_new"), final.get("total_applied"),
                 final.get("total_emailed"), final.get("drip_emails_sent"))
    except Exception:  # noqa: BLE001
        log.exception("Pipeline crashed")


def start_scheduler(dry_run: bool) -> BackgroundScheduler:
    hh, mm = config.SCHEDULE_TIME.split(":")
    sched = BackgroundScheduler(timezone=pytz.timezone(config.TIMEZONE))
    sched.add_job(run_job, CronTrigger(hour=int(hh), minute=int(mm)), kwargs={"dry_run": dry_run},
                  id="daily_run", misfire_grace_time=3600, coalesce=True)
    sched.start()
    log.info("Scheduler started: daily at %s %s", config.SCHEDULE_TIME, config.TIMEZONE)
    return sched


def main() -> None:
    ap = argparse.ArgumentParser(description="Autonomous AI Job Application Agent")
    ap.add_argument("--dry-run", action="store_true", help="run all logic without sending emails or applying")
    ap.add_argument("--run-now", action="store_true", help="run the pipeline immediately and exit")
    ap.add_argument("--dashboard-only", action="store_true", help="only start the Flask dashboard")
    ap.add_argument("--port", type=int, default=config.DASHBOARD_PORT)
    args = ap.parse_args()

    setup_logging()
    db.init_db()

    if args.run_now:
        run_job(args.dry_run)
        return
    from dashboard.app import create_app
    if not args.dashboard_only:
        start_scheduler(args.dry_run)
    create_app().run(host="0.0.0.0", port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
