"""Flask dashboard: Overview, Jobs, Emails, Logs + REST API (AJAX, no page reloads)."""
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

import config
from database import db_manager as db


def _latest_report() -> str:
    files = sorted(config.REPORT_DIR.glob("report_*.html"))
    return files[-1].read_text(encoding="utf-8") if files else "<p style='font-family:sans-serif'>No report generated yet. Run <code>python main.py --run-now --dry-run</code>.</p>"


def create_app() -> Flask:
    db.init_db()
    app = Flask(__name__)
    CORS(app)

    # ---------- pages
    @app.route("/")
    def overview():
        return render_template("overview.html", page="overview")

    @app.route("/jobs")
    def jobs():
        return render_template("jobs.html", page="jobs")

    @app.route("/emails")
    def emails():
        return render_template("emails.html", page="emails")

    @app.route("/logs")
    def logs():
        return render_template("logs.html", page="logs")

    @app.route("/report/latest")
    def report_latest():
        return _latest_report()

    # ---------- REST API
    @app.route("/api/metrics")
    def api_metrics():
        return jsonify(db.get_metrics())

    @app.route("/api/trend")
    def api_trend():
        return jsonify(db.get_daily_stats(7))

    @app.route("/api/jobs")
    def api_jobs():
        return jsonify(db.get_jobs(limit=int(request.args.get("limit", 200)),
                                   status=request.args.get("status") or None,
                                   portal=request.args.get("portal") or None))

    @app.route("/api/emails")
    def api_emails():
        return jsonify(db.get_emails(200))

    @app.route("/api/logs")
    def api_logs():
        f = config.LOG_DIR / "agent.log"
        lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()[-300:] if f.exists() else []
        return jsonify({"lines": lines})

    return app
