"""
Typed exceptions for external-dependency failures.

ExternalServiceError is the one exception type every wrapper in this
codebase raises once retries are exhausted (Rule 9) - regardless of
whether the underlying failure came from Groq, Tavily, or ChromaDB. This
means calling code (agents, the workflow graph, the judge) only ever
needs to handle one exception type, and can inspect `.service_name` /
`.operation` if it needs to branch on which dependency failed.

Phase 3/4 wrapper modules may subclass this (e.g. a future
`ChromaConnectionError`) if a specific failure mode needs distinct
handling, but every subclass must still be catchable as
ExternalServiceError.
"""


class ExternalServiceError(Exception):
    """Raised when an external dependency call fails after all retry attempts."""

    def __init__(
        self,
        *,
        service_name: str,
        operation: str,
        original_exception: Exception | None = None,
        attempts: int | None = None,
    ) -> None:
        self.service_name = service_name
        self.operation = operation
        self.original_exception = original_exception
        self.attempts = attempts

        message = f"{service_name} failed during '{operation}'"
        if attempts is not None:
            message += f" after {attempts} attempt(s)"
        if original_exception is not None:
            message += f": {original_exception}"

        super().__init__(message)