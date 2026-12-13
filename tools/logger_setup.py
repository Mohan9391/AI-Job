"""Structured logging: colourised console + daily rotating file (logs/agent.log)."""
import logging
from logging.handlers import TimedRotatingFileHandler

import colorlog

import config

_configured = False


def setup_logging(level=logging.INFO) -> None:
    global _configured
    if _configured:
        return
    root = logging.getLogger()
    root.setLevel(level)
    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    fh = TimedRotatingFileHandler(config.LOG_DIR / "agent.log", when="midnight", backupCount=30, encoding="utf-8")
    fh.setFormatter(logging.Formatter(fmt))
    ch = colorlog.StreamHandler()
    ch.setFormatter(colorlog.ColoredFormatter("%(log_color)s" + fmt))
    root.addHandler(fh)
    root.addHandler(ch)
    for noisy in ("urllib3", "werkzeug", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    _configured = True
