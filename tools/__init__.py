"""
Third-party API wrappers for VentureForge AI.

Per Rule 9, every external dependency is isolated behind a dedicated
wrapper here. Agents and workflow code depend only on these wrappers,
never on the Groq/Tavily SDKs directly. This keeps failure handling
(retry, exponential backoff, timeout, graceful fallback) in one place
and makes the rest of the codebase trivially testable via mocking.
"""
