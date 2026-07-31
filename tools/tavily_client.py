"""
Dedicated Tavily wrapper (Rule 9).

Wraps tavily-python's AsyncTavilyClient behind a small typed result
(TavilySearchResult) so callers never see the raw provider response
shape. No agent imports tavily-python directly.

Per Part 3 "Reliability": "Tavily failure -> continue with available
information, mark research quality as reduced." This is the opposite
failure philosophy from groq_client.py, which lets ExternalServiceError
propagate. Here, search() deliberately CATCHES ExternalServiceError
after call_with_reliability exhausts its retries, logs it, and returns a
degraded-but-valid TavilySearchResult instead of raising - because a
search-tool outage should not take down the whole graph run the way an
LLM outage does. The Market Research agent (Phase 4) checks
`result.degraded` and marks its ResearchReport.research_quality
accordingly, rather than this module making that domain decision itself.
"""

from functools import lru_cache

from pydantic import BaseModel, Field
from tavily import AsyncTavilyClient

from config.settings import get_settings
from utils.exceptions import ExternalServiceError
from utils.logging import get_logger
from utils.reliability import call_with_reliability

logger = get_logger(__name__)


class TavilySearchHit(BaseModel):
    """One search result, trimmed to the fields agents actually use."""

    title: str = Field(default="")
    url: str = Field(default="")
    content: str = Field(default="")
    score: float | None = None


class TavilySearchResult(BaseModel):
    """
    Typed result of one Tavily search.

    `degraded=True` means the search failed after retries and `hits` is
    empty - the caller should proceed with whatever other evidence it
    has rather than treating this as a fatal error.
    """

    query: str
    hits: list[TavilySearchHit] = Field(default_factory=list)
    degraded: bool = False
    degradation_reason: str | None = None


@lru_cache
def _get_client() -> AsyncTavilyClient:
    settings = get_settings()
    return AsyncTavilyClient(api_key=settings.tavily_api_key)


async def search(
    query: str,
    *,
    max_results: int = 5,
    search_depth: str = "advanced",
) -> TavilySearchResult:
    """
    Run one Tavily search. Never raises - on failure, returns a
    TavilySearchResult with degraded=True and an empty hit list, per the
    graceful-degradation policy documented in this module's docstring.
    """

    async def _op() -> dict:
        return await _get_client().search(
            query=query, max_results=max_results, search_depth=search_depth
        )

    try:
        raw = await call_with_reliability(_op, service_name="tavily", operation="search")
    except ExternalServiceError as exc:
        logger.warning("tavily_search_degraded", query=query, error=str(exc))
        return TavilySearchResult(
            query=query, hits=[], degraded=True, degradation_reason=str(exc)
        )

    hits = [
        TavilySearchHit(
            title=r.get("title", ""),
            url=r.get("url", ""),
            content=r.get("content", ""),
            score=r.get("score"),
        )
        for r in raw.get("results", [])
    ]
    return TavilySearchResult(query=query, hits=hits, degraded=False)