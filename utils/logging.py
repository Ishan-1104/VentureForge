"""
Structured logging setup for VentureForge AI.

Per Part 3 "Observability", every agent/node execution must log name,
timestamps, duration, confidence (+ sub-scores), retry count, and
routing decisions - and the UI's Agent Monitor page needs to read these
back out. structlog is used (instead of stdlib logging with string
formatting) specifically so those fields stay structured key-value data
all the way through, rather than being embedded in a message string that
the UI would have to regex back apart.

configure_logging() is called once, at process start (Streamlit entry
point in Phase 7, or a test fixture in Phase 8). Every other module just
calls get_logger(__name__).
"""

import logging
import sys

import structlog

from config.settings import get_settings

_configured = False


def configure_logging() -> None:
    """
    Configure structlog + stdlib logging together.

    Idempotent: safe to call multiple times (e.g. once from the
    Streamlit entrypoint, again from a test fixture) without doubling
    log output, since Streamlit's script-rerun model can otherwise
    re-trigger module-level setup code repeatedly.
    """
    global _configured
    if _configured:
        return

    settings = get_settings()
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    _configured = True


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """
    Return a structlog logger bound to `name` (conventionally __name__).

    Ensures configure_logging() has run first, so callers never need to
    remember to configure logging themselves before using it.
    """
    if not _configured:
        configure_logging()
    return structlog.get_logger(name)