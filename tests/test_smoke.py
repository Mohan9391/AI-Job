"""Smoke tests: pytest -q"""
import importlib

import pytest


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    from database import db_manager as db
    db.init_db()


def test_hash_and_dedup():
    from database import db_manager as db
    h = db.make_job_hash("https://x.com/job/1/")
    assert h == db.make_job_hash("https://x.com/job/1") and len(h) == 16
    assert db.insert_job({"job_hash": h, "url": "u", "title": "ML Intern"})
    assert not db.insert_job({"job_hash": h, "url": "u", "title": "ML Intern"})


def test_filter_rules():
    from agent.nodes.filter_node import passes_rules
    ok = {"title": "Machine Learning Intern", "description": "python, 0-2 years", "url": "u"}
    assert passes_rules(ok)
    assert not passes_rules({**ok, "title": "Java Developer"})
    assert not passes_rules({**ok, "title": "Senior ML Engineer"})
    assert not passes_rules({**ok, "description": "python, 5+ years experience"})
    assert passes_rules({**ok, "title": "Python Developer (JavaScript)"})   # 'java' must not match 'javascript'


def test_json_parsing():
    from tools.llm_client import parse_json
    assert parse_json('```json\n[{"id":0,"score":7}]\n```')[0]["score"] == 7
    assert parse_json('Here you go: [{"id":1}]')[0]["id"] == 1


def test_reply_classifier():
    from tools.inbox_monitor import classify_reply
    assert classify_reply("mailer-daemon@x", "Delivery Status Notification", "") == "bounce"
    assert classify_reply("hr@x.com", "Automatic reply: out of office", "") == "auto-reply"
    assert classify_reply("hr@x.com", "Re: your application", "let's talk") == "positive"


def test_drip_exactly_once():
    from database import db_manager as db
    assert db.import_drip_contacts([{"email": "a@b.com"}]) == 1
    assert db.import_drip_contacts([{"email": "A@b.com"}]) == 0


def test_graph_routing():
    from agent.graph import route_after_filter, route_after_score
    assert route_after_filter({"total_new": 0}) == "hr_drip"
    assert route_after_filter({"total_new": 3}) == "score"
    assert route_after_score({"jobs_to_apply": []}) == "hr_drip"


def test_graph_dry_run_end_to_end(monkeypatch):
    pytest.importorskip("langgraph")
    from agent import graph
    from agent.nodes import scrape_node
    monkeypatch.setattr(scrape_node, "REGISTRY", {"remoteok": lambda: [
        {"title": "ML Intern", "company": "Acme", "location": "Remote", "portal": "remoteok",
         "url": "https://r.io/1", "description": "python machine learning"}]})
    import config
    monkeypatch.setattr(config, "ENABLED_SCRAPERS", ["remoteok"])
    final = graph.run_pipeline(dry_run=True)
    assert final["total_scraped"] == 1 and final["total_new"] == 1 and final["report_html"]
