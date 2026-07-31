"""
Base reliability wrapper: retry + exponential backoff + timeout + logging.

Built once here (Rule 9), reused unchanged by every external-dependency
client: Groq and Tavily (tools/, Phase 3/4), ChromaDB (memory/, Phase 3),
and the judge model's Groq call (Reflection Node, Phase 6).

Deliberately generic about WHAT happens on final failure: this function
always raises ExternalServiceError after exhausting retries. It is each
specific client's job - not this wrapper's - to decide whether to let
that exception propagate (Groq: "raise ... graph catches it, no crash",
per Part 3 "Reliability") or catch it and degrade gracefully (Tavily:
"continue with available information, mark research quality as
reduced"). Keeping that decision at the call site keeps this wrapper
single-purpose and keeps two different failure philosophies out of one
shared function.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

from tenacity import AsyncRetrying, RetryError, stop_after_attempt, wait_exponential

from config.settings import get_settings
from utils.exceptions import ExternalServiceError
from utils.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


async def call_with_reliability(
    func: Callable[..., Awaitable[T]],
    *args,
    service_name: str,
    operation: str,
    max_retries: int | None = None,
    timeout_seconds: float | None = None,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
    **kwargs,
) -> T:
    """
    Call `func(*args, **kwargs)` with retry, exponential backoff, and a
    per-attempt timeout, logging every attempt.

    Args:
        func: an async callable - the raw provider SDK call, e.g.
            `client.chat.completions.create`.
        service_name: short label for logs/exceptions, e.g. "groq", "tavily".
        operation: what was being attempted, e.g. "chat_completion",
            "search", "upsert" - shows up in logs and in the raised
            exception's message.
        max_retries / timeout_seconds: override the values in Settings
            (e.g. the judge call might want a longer timeout); default
            to Settings.max_retries / Settings.request_timeout_seconds.
        retryable_exceptions: which exception types should trigger a
            retry. Defaults to all Exceptions; callers can narrow this
            (e.g. only retry on connection/rate-limit errors, not on a
            malformed-request error that will never succeed on retry).

    Raises:
        ExternalServiceError: if every attempt fails. This is the ONLY
        exception type this function raises - callers never need to
        catch provider-specific exceptions directly.
    """
    settings = get_settings()
    resolved_max_retries = max_retries if max_retries is not None else settings.max_retries
    resolved_timeout = (
        timeout_seconds if timeout_seconds is not None else settings.request_timeout_seconds
    )

    attempt_number = 0
    last_exception: Exception | None = None

    try:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(resolved_max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10),
        ):
            with attempt:
                attempt_number += 1
                start = time.monotonic()
                try:
                    result = await asyncio.wait_for(
                        func(*args, **kwargs), timeout=resolved_timeout
                    )
                except retryable_exceptions as exc:
                    last_exception = exc
                    logger.warning(
                        "external_call_attempt_failed",
                        service=service_name,
                        operation=operation,
                        attempt=attempt_number,
                        max_retries=resolved_max_retries,
                        error=str(exc),
                    )
                    raise

                duration = time.monotonic() - start
                logger.info(
                    "external_call_succeeded",
                    service=service_name,
                    operation=operation,
                    attempt=attempt_number,
                    duration_seconds=round(duration, 3),
                )
                return result
    except RetryError as exc:
        logger.error(
            "external_call_exhausted_retries",
            service=service_name,
            operation=operation,
            attempts=attempt_number,
        )
        raise ExternalServiceError(
            service_name=service_name,
            operation=operation,
            original_exception=last_exception,
            attempts=attempt_number,
        ) from (last_exception or exc)

    # Defensive - AsyncRetrying always either returns above or raises
    # RetryError before reaching here. Kept so a future tenacity
    # behavior change fails loudly (as ExternalServiceError) rather than
    # silently returning None.
    raise ExternalServiceError(
        service_name=service_name,
        operation=operation,
        original_exception=last_exception,
        attempts=attempt_number,
    )