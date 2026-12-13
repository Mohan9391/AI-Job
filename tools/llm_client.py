"""Gemini wrapper: rate limiting, exponential backoff on 429, JSON parsing, fallbacks."""
import json
import logging
import re
import threading
import time

import config

log = logging.getLogger(__name__)
_lock = threading.Lock()
_last_call = 0.0
BACKOFF = [5, 10, 20, 40]


def _throttle() -> None:
    """Keep under GEMINI_MAX_RPM."""
    global _last_call
    with _lock:
        gap = 60.0 / max(config.GEMINI_MAX_RPM, 1)
        wait = _last_call + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()


def strip_fences(text: str) -> str:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_json(text: str):
    """Parse JSON from an LLM reply (handles code fences and leading/trailing prose)."""
    cleaned = strip_fences(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r"(\[.*\]|\{.*\})", cleaned, re.S)
        if m:
            return json.loads(m.group(1))
        raise


def generate_text(prompt: str) -> str:
    """Call Gemini with exponential backoff (5s->10s->20s->40s) on 429 errors."""
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")
    from google import genai
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    for attempt in range(len(BACKOFF) + 1):
        _throttle()
        try:
            resp = client.models.generate_content(model=config.GEMINI_MODEL, contents=prompt)
            return resp.text or ""
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            rate_limited = "429" in msg or "RESOURCE_EXHAUSTED" in msg or "rate" in msg.lower()
            if rate_limited and attempt < len(BACKOFF):
                log.warning("Gemini 429 - retrying in %ss (attempt %d)", BACKOFF[attempt], attempt + 1)
                time.sleep(BACKOFF[attempt])
                continue
            raise


def generate_json(prompt: str):
    """Prompt is expected to end with the 'Return ONLY valid JSON' instruction."""
    return parse_json(generate_text(prompt))
