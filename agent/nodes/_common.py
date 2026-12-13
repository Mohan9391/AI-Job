"""Shared helpers for nodes: error-resilience decorator, profile loader, human-like delay."""
import functools
import json
import logging
import random
import time

import config


def safe_node(fn):
    """One failing node must never crash the whole pipeline: log it, record it, continue."""
    @functools.wraps(fn)
    def wrapper(state):
        log = logging.getLogger(fn.__module__)
        log.info("=== node: %s ===", fn.__name__)
        try:
            return fn(state) or {}
        except Exception as e:  # noqa: BLE001
            log.exception("Node %s failed: %s", fn.__name__, e)
            return {"errors": list(state.get("errors", [])) + [f"{fn.__name__}: {e}"]}
    return wrapper


def load_profile() -> dict:
    try:
        return json.loads(config.PROFILE_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def human_delay(a: float = None, b: float = None) -> None:
    time.sleep(random.uniform(a or config.APPLY_DELAY_MIN, b or config.APPLY_DELAY_MAX))
