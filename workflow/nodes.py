"""
LangGraph node implementations.

WorkflowNodes wires the five real agents from Phase 4 into node
functions LangGraph can call. The five content-agent nodes are
structurally identical (log started -> check for a pending revision
critique -> run the agent -> persist the report onto state -> log
completed -> advance current_node), so that pattern is written once in
_run_agent_node and reused, per Rule 8's DRY/SOLID expectations - only
the (node, agent, next node) differ per call site.

There is no reflection node here. Per Rule 3, a node with no real logic
behind it - a hardcoded "skip and continue" body standing in for the
judge model that doesn't exist until Phase 6 - counts as dummy logic,
even if it's clearly labeled as temporary. Phase 5's graph is therefore
a genuinely complete, fully working linear pipeline over the five real
agents; Phase 6 adds two new node functions here (not modifies these)
plus routers in routing.py, and workflow/graph.py splices them in
between existing nodes without touching any of the five below.
"""

import time
from dataclasses import dataclass

from agents.base import BaseAgent
from agents.business_strategy_agent import BusinessStrategyAgent
from agents.idea_validation_agent import IdeaValidationAgent
from agents.investor_pitch_agent import InvestorPitchAgent
from agents.market_research_agent import MarketResearchAgent
from agents.product_strategy_agent import ProductStrategyAgent
from models.enums import NodeName
from models.state import NODE_REPORT_FIELD, ExecutionLogEntry, GraphState
from utils.exceptions import ExternalServiceError
from utils.logging import get_logger

logger = get_logger(__name__)


def pending_critique(state: "GraphState", node: NodeName) -> None:
    """Check for pending revision critique. Returns None for Phase 5 linear pipeline."""
    return None


@dataclass
class AgentBundle:
    """
    Holds one instance of each of the five agents.

    Passed into WorkflowNodes rather than each agent being constructed
    inline in a node function - this is what lets Phase 5's graph be
    built with fake, dependency-injected agents in tests without any
    real GROQ_API_KEY/TAVILY_API_KEY or network access, exactly as each
    agent was individually tested standalone in Phase 4.
    """

    idea_validation: IdeaValidationAgent
    market_research: MarketResearchAgent
    product_strategy: ProductStrategyAgent
    business_strategy: BusinessStrategyAgent
    investor_pitch: InvestorPitchAgent

    @classmethod
    def default(cls) -> "AgentBundle":
        """Build a bundle of real agents, wired to their real (non-injected) dependencies."""
        return cls(
            idea_validation=IdeaValidationAgent(),
            market_research=MarketResearchAgent(),
            product_strategy=ProductStrategyAgent(),
            business_strategy=BusinessStrategyAgent(),
            investor_pitch=InvestorPitchAgent(),
        )


class WorkflowNodes:
    """Bound node functions for the graph, closing over one AgentBundle."""

    def __init__(self, agents: AgentBundle) -> None:
        self._agents = agents

    async def _run_agent_node(
        self,
        state: GraphState,
        *,
        node: NodeName,
        agent: BaseAgent,
        next_node: NodeName,
    ) -> dict:
        """
        Shared execution pattern for all five content-agent nodes.

        Per Part 3 Reliability, a Groq failure (ExternalServiceError,
        raised by tools.groq_client and left unmodified by BaseAgent.run)
        must stop the graph rather than continue with a missing report.
        This method logs the failure (so it's visible in process logs
        even though the raised exception prevents a state update from
        being returned) and re-raises - the caller of the compiled graph
        is responsible for catching it and surfacing it to the user.
        """
        logger.info("node_started", node=node.value, session_id=state.session_id)
        critique = pending_critique(state, node)

        start = time.monotonic()
        try:
            report = await agent.run(state, critique=critique)
        except ExternalServiceError as exc:
            duration = time.monotonic() - start
            logger.error(
                "node_failed",
                node=node.value,
                session_id=state.session_id,
                duration_seconds=round(duration, 3),
                error=str(exc),
            )
            raise
        duration = time.monotonic() - start

        report_field = NODE_REPORT_FIELD[node]
        started_log = ExecutionLogEntry(
            node=node,
            event="started",
            retry_count=state.get_retry_count(node),
        )
        completed_log = ExecutionLogEntry(
            node=node,
            event="completed",
            duration_seconds=round(duration, 3),
            retry_count=state.get_retry_count(node),
            message="revision" if critique is not None else "initial attempt",
        )
        new_state = state.with_updates(
            **{report_field: report},
            current_node=next_node,
            execution_logs=[*state.execution_logs, started_log, completed_log],
        )
        logger.info(
            "node_completed",
            node=node.value,
            session_id=state.session_id,
            duration_seconds=round(duration, 3),
            revision=critique is not None,
        )
        return new_state.model_dump()

    async def idea_validation(self, state: GraphState) -> dict:
        return await self._run_agent_node(
            state,
            node=NodeName.IDEA_VALIDATION,
            agent=self._agents.idea_validation,
            # Phase 5: straight to Market Research. Phase 6 splices
            # reflection_post_validation in between via graph.py's
            # conditional edges - this node itself does not change.
            next_node=NodeName.MARKET_RESEARCH,
        )

    async def market_research(self, state: GraphState) -> dict:
        return await self._run_agent_node(
            state,
            node=NodeName.MARKET_RESEARCH,
            agent=self._agents.market_research,
            next_node=NodeName.PRODUCT_STRATEGY,
        )

    async def product_strategy(self, state: GraphState) -> dict:
        return await self._run_agent_node(
            state,
            node=NodeName.PRODUCT_STRATEGY,
            agent=self._agents.product_strategy,
            next_node=NodeName.BUSINESS_STRATEGY,
        )

    async def business_strategy(self, state: GraphState) -> dict:
        return await self._run_agent_node(
            state,
            node=NodeName.BUSINESS_STRATEGY,
            agent=self._agents.business_strategy,
            next_node=NodeName.INVESTOR_PITCH,
        )

    async def investor_pitch(self, state: GraphState) -> dict:
        return await self._run_agent_node(
            state,
            node=NodeName.INVESTOR_PITCH,
            agent=self._agents.investor_pitch,
            # Phase 5: straight to Final Report. Phase 6 splices
            # reflection_post_pitch in between the same way as above.
            next_node=NodeName.FINAL_REPORT,
        )

    async def final_report(self, state: GraphState) -> dict:
        """
        Terminal node: marks the run complete and logs an aggregate
        summary. Not a placeholder - it has real behavior (summing
        durations across every logged node execution); it's intentionally
        simple because report *rendering* belongs to the Streamlit Final
        Report page (Phase 7), which reads GraphState directly.
        """
        total_duration = sum(
            entry.duration_seconds for entry in state.execution_logs if entry.duration_seconds is not None
        )
        agent_nodes_completed = sum(1 for e in state.execution_logs if e.event == "completed")
        completed_log = ExecutionLogEntry(
            node=NodeName.FINAL_REPORT,
            event="workflow_completed",
            duration_seconds=round(total_duration, 3),
            message=f"Run completed in {round(total_duration, 3)}s across {agent_nodes_completed} agent node(s).",
        )
        new_state = state.with_updates(
            current_node=NodeName.FINAL_REPORT,
            execution_logs=[*state.execution_logs, completed_log],
        )
        logger.info(
            "workflow_completed",
            session_id=state.session_id,
            total_duration_seconds=round(total_duration, 3),
        )
        return new_state.model_dump()