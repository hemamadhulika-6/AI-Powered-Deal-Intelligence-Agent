"""Structured logging configuration that redacts secrets and sensitive payloads."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone

_SECRET_PATTERN = re.compile(
    r"(api[_-]?key|password|secret|authorization|bearer\s+[A-Za-z0-9\-_.]+)",
    re.IGNORECASE,
)


def sanitize_log_text(value: str, max_len: int = 240) -> str:
    if not value:
        return ""
    cleaned = _SECRET_PATTERN.sub("[REDACTED]", value)
    if len(cleaned) > max_len:
        return cleaned[:max_len] + "...[truncated]"
    return cleaned


class StructuredJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_log_text(record.getMessage(), max_len=500),
        }
        if hasattr(record, "extra_data") and isinstance(record.extra_data, dict):
            payload["context"] = record.extra_data
        return json.dumps(payload, default=str)


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("dealmind")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


logger = setup_logging()
