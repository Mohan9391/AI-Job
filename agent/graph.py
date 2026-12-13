"""LangGraph StateGraph definition and node wiring.

load_memory -> scrape -> filter --(new jobs?)--> score --(jobs to apply?)--> apply -> email -> hr_drip
                              \\--(none)-------------------------------------------------> hr_drip
hr_drip -> save_memory -> report -> END
"""
from langgraph.graph import StateGraph, START, END

from agent.state import AgentState
from agent.nodes.load_memory_node import load_memory
from agent.nodes.scrape_node import scrape
from agent.nodes.filter_node import filter_jobs
from agent.nodes.score_node import score
from agent.nodes.apply_node import apply
from agent.nodes.email_node import email
from agent.nodes.hr_drip_node import hr_drip
from agent.nodes.save_memory_node import save_memory
from agent.nodes.report_node import report


def route_after_filter(state: AgentState) -> str:
    """No new jobs today -> skip score/apply/email and go straight to the HR drip campaign."""
    return "score" if state.get("total_new", 0) > 0 else "hr_drip"


def route_after_score(state: AgentState) -> str:
    return "apply" if state.get("jobs_to_apply") else "hr_drip"


def build_graph():
    g = StateGraph(AgentState)
    g.add_node("load_memory", load_memory)
    g.add_node("scrape", scrape)
    g.add_node("filter", filter_jobs)
    g.add_node("score", score)
    g.add_node("apply", apply)
    g.add_node("email", email)
    g.add_node("hr_drip", hr_drip)
    g.add_node("save_memory", save_memory)
    g.add_node("report", report)

    g.add_edge(START, "load_memory")
    g.add_edge("load_memory", "scrape")
    g.add_edge("scrape", "filter")
    g.add_conditional_edges("filter", route_after_filter, {"score": "score", "hr_drip": "hr_drip"})
    g.add_conditional_edges("score", route_after_score, {"apply": "apply", "hr_drip": "hr_drip"})
    g.add_edge("apply", "email")
    g.add_edge("email", "hr_drip")
    g.add_edge("hr_drip", "save_memory")
    g.add_edge("save_memory", "report")
    g.add_edge("report", END)
    return g.compile()


def run_pipeline(dry_run: bool = False) -> dict:
    from agent.state import initial_state
    return build_graph().invoke(initial_state(dry_run))
