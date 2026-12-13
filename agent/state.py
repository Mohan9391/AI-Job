"""Shared state contract for every LangGraph node (design this first!)."""
import time
from typing import Dict, List, TypedDict


class AgentState(TypedDict):
    # control
    dry_run: bool
    started_at: float
    errors: List[str]
    # memory
    memory_context: str
    # scrape
    raw_jobs: List[Dict]
    total_scraped: int
    # filter
    new_jobs: List[Dict]
    total_new: int
    # score
    scored_jobs: List[Dict]
    jobs_to_apply: List[Dict]
    # apply
    application_results: List[Dict]
    jobs_for_email: List[Dict]
    total_applied: int
    total_failed: int
    # email
    emails_sent: List[Dict]
    total_emailed: int
    # hr drip
    drip_emails_sent: int
    # report
    replies: Dict
    report_html: str


def initial_state(dry_run: bool = False) -> AgentState:
    return AgentState(
        dry_run=dry_run, started_at=time.time(), errors=[], memory_context="",
        raw_jobs=[], total_scraped=0, new_jobs=[], total_new=0, scored_jobs=[], jobs_to_apply=[],
        application_results=[], jobs_for_email=[], total_applied=0, total_failed=0,
        emails_sent=[], total_emailed=0, drip_emails_sent=0, replies={}, report_html="")
