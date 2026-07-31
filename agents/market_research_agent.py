"""
Market & Competitor Research Agent.

The only one of the five agents with Tavily access. Per Part 3's Agent 2
responsibilities: "Save raw search results -> RAG Collection. Save
structured conclusions -> Shared Memory." The RAG write happens here,
inside _build_user_prompt, alongside the search calls themselves - this
keeps "decide what to search for" and "persist what was found" colocated
in the one place this agent actually knows what it searched for and why.

Both the search client and the RAG store are constructor-injectable, so
this agent can be tested standalone against a fake search function with
no real Tavily key or network access.
"""

from typing import ClassVar, Protocol

from agents.base import BaseAgent
from memory.rag_store import RagStore
from models.enums import NodeName
from models.reports import ResearchReport, ValidationReport
from models.state import GraphState
from tools.tavily_client import TavilySearchResult
from tools.tavily_client import search as default_tavily_search


class TavilySearchFn(Protocol):
    async def __call__(
        self, query: str, *, max_results: int = ..., search_depth: str = ...
    ) -> TavilySearchResult: ...


class MarketResearchAgent(BaseAgent[ResearchReport]):
    node: ClassVar[NodeName] = NodeName.MARKET_RESEARCH
    report_model: ClassVar[type[ResearchReport]] = ResearchReport
    prompt_filename: ClassVar[str] = "market_research_prompt.md"

    def __init__(
        self,
        *,
        memory=None,
        generate_fn=None,
        rag_store: RagStore | None = None,
        tavily_search: TavilySearchFn | None = None,
    ) -> None:
        super().__init__(memory=memory, generate_fn=generate_fn)
        self._rag = rag_store or RagStore()
        self._search = tavily_search or default_tavily_search

    def _build_search_queries(self, startup_idea: str) -> list[str]:
        """
        A small, fixed set of queries covering what this agent's
        ResearchReport needs to be grounded on: market size/trends,
        named competitors, and exploitable gaps. Kept fixed (not
        LLM-generated) so this agent's search behavior stays
        deterministic and cheap to reason about / test.
        """
        return [
            f"{startup_idea} market size and trends",
            f"{startup_idea} competitors",
            f"{startup_idea} market gaps opportunities",
        ]

    async def _build_user_prompt(self, state: GraphState, critique: str | None) -> str:
        validation = await self._memory.get_report(
            state.session_id, NodeName.IDEA_VALIDATION, ValidationReport
        )

        queries = self._build_search_queries(state.startup_idea)
        results: list[TavilySearchResult] = [
            await self._search(query, max_results=5) for query in queries
        ]

        any_degraded = any(r.degraded for r in results)
        all_hits = [(hit, result.query) for result in results for hit in result.hits]

        if all_hits:
            documents = [hit.content for hit, _ in all_hits]
            sources = [hit.url for hit, _ in all_hits]
            await self._rag.add_documents(state.session_id, documents, sources)

        if all_hits:
            findings_text = "\n\n".join(
                f"Source: {hit.url}\nTitle: {hit.title}\n{hit.content}" for hit, _ in all_hits
            )
        else:
            findings_text = "(no search results available)"

        prompt = (
            f"Startup idea:\n{state.startup_idea}\n\n"
            f"Prior validation summary:\n"
            f"{validation.reasoning if validation else '(no validation report found)'}\n\n"
            f"Raw research findings (cite these sources where relevant):\n{findings_text}\n"
        )

        if any_degraded:
            prompt += (
                "\nNOTE: One or more searches failed and returned no results. "
                "Treat coverage as partial, be conservative about claims not "
                "directly supported by the findings above, and set "
                "research_quality to 'reduced'.\n"
            )

        if critique is not None:
            prior = await self._memory.get_report(state.session_id, self.node, ResearchReport)
            prompt += self._build_revision_block(prior, critique)

        return prompt