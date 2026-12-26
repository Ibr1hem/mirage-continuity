"""Structured logging setup (structlog).

Per spec section 41/46: no hidden model reasoning in logs, no full prompts
logged by default, secrets redacted. Redaction itself lives in
``mirage.security.redaction`` and is wired in as a structlog processor here.
"""

from __future__ import annotations

import logging
import sys

import structlog
from structlog.typing import EventDict, WrappedLogger

from mirage.security.redaction import redact_event

_CONFIGURED = False


def configure_logging(level: str = "INFO") -> None:
    """Idempotently configure structlog + stdlib logging for the process."""
    global _CONFIGURED

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper(), logging.INFO),
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _redaction_processor,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper(), logging.INFO)
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _CONFIGURED = True


def _redaction_processor(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    return redact_event(dict(event_dict))


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    if not _CONFIGURED:
        configure_logging()
    return structlog.get_logger(name)
