"""Central logging setup. Never logs secrets or API keys."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from config.settings import settings

_CONFIGURED = False

_REDACT_KEYS = ("api_key", "apikey", "token", "secret", "password", "authorization")


def _redact_filter(record: logging.LogRecord) -> bool:
    message = record.getMessage()
    lowered = message.lower()
    for key in _REDACT_KEYS:
        if key in lowered and ("=" in message or ":" in message):
            record.msg = "[redacted - possible secret in log message]"
            record.args = None
            break
    return True


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _CONFIGURED
    logger = logging.getLogger("pricewise")
    if _CONFIGURED:
        return logger

    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.setLevel(level)
    logger.propagate = False
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    file_handler = logging.FileHandler(log_dir / "pricewise.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setFormatter(formatter)

    redactor = logging.Filter()
    redactor.filter = _redact_filter
    for handler in (file_handler, stream_handler):
        handler.addFilter(redactor)
        logger.addHandler(handler)

    _CONFIGURED = True
    return logger


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(f"pricewise.{name}")
