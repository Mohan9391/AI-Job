"""Node 04: ONE batched Gemini call scores every job 0-10; falls back to a heuristic if the LLM fails."""
import logging

import config
from agent.nodes._common import safe_node, load_profile
from database import db_manager as db
from tools import llm_client

log = logging.getLogger(__name__)


def build_prompt(profile: dict, jobs: list) -> str:
    lines = [f"[{i}] {j['title']} | {j['company']} | {j['location']} | {j['portal']} | "
             f"{j['description'][:300].replace(chr(10), ' ')}" for i, j in enumerate(jobs)]
    return (
        "You are a strict technical recruiter scoring job listings for ONE candidate.\n"
        f"CANDIDATE PROFILE:\n- Level: {profile.get('level')}\n- Skills: {', '.join(profile.get('skills', []))}\n"
        f"- Target roles: {', '.join(profile.get('target_roles', []))}\n- Preferences: {profile.get('preferences')}\n\n"
        "Score each job from 0 to 10 for relevance. Penalise senior roles (5+ years) heavily and reward "
        "entry-level/intern/fresher roles whose skills match the candidate.\n\nJOBS:\n" + "\n".join(lines) + "\n\n"
        'Return a JSON array, one object per job: {"id": <int>, "score": <0-10 number>, '
        '"skills_match": <0-1 number>, "seniority_penalty": <0-5 number>, "reason": "<max 12 words>"}.\n'
        "Return ONLY valid JSON. No markdown, no explanation.")


def heuristic_score(job: dict, profile: dict) -> float:
    text = f"{job['title']} {job['description']}".lower()
    hits = sum(1 for s in profile.get("skills", []) if s.lower() in text)
    bonus = 1.5 if any(k in job["title"].lower() for k in ("intern", "junior", "fresher", "entry", "trainee")) else 0
    return round(min(10.0, 2.5 + 1.2 * hits + bonus), 1)


@safe_node
def score(state):
    jobs = state.get("new_jobs", [])[: config.MAX_JOBS_TO_SCORE]
    profile = load_profile()
    scores = {}
    try:
        data = llm_client.generate_json(build_prompt(profile, jobs))
        for row in data:
            scores[int(row["id"])] = (float(row["score"]),
                                      f"skills_match={row.get('skills_match')}, seniority_penalty="
                                      f"{row.get('seniority_penalty')}; {row.get('reason', '')}")
        log.info("LLM scored %d/%d jobs", len(scores), len(jobs))
    except Exception as e:  # noqa: BLE001
        log.error("LLM scoring failed (%s) - using heuristic fallback", e)
    scored = []
    for i, job in enumerate(jobs):
        sc, note = scores.get(i) or (heuristic_score(job, profile), "heuristic fallback")
        sc = max(0.0, min(10.0, sc))
        job["score"], job["score_notes"] = sc, note
        db.update_score(job["job_hash"], sc, note)
        scored.append(job)
        log.info("score %.1f | %s @ %s (%s)", sc, job["title"][:60], job["company"], note)
    scored.sort(key=lambda j: j["score"], reverse=True)
    top = [j for j in scored if j["score"] >= config.MIN_SCORE][: config.MAX_APPLY_PER_DAY]
    log.info("Top-N selected: %d (threshold %.1f)", len(top), config.MIN_SCORE)
    return {"scored_jobs": scored, "jobs_to_apply": top}
