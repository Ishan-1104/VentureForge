"""
Shared LangGraph state for VentureForge AI.

GraphState is the single object threaded through every node in the
workflow (Phase 5+). It is intentionally the *only* place cross-node data
lives - agents receive it, read what they need, and return updates to it;
nothing is passed around as loose function arguments or global state.

A note on where logic lives: GraphState carries a few small helper
methods (`with_updates`, `increment_retry`, `with_log_entry`). These are
NOT orchestration decisions - they don't decide what should happen next,
only how the bookkeeping (version increment, timestamp, counter math)
gets applied consistently once a workflow node has already decided what
to change. Actual routing decisions live in workflow/ (Rule 10).
"""

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from models.common import ConfidenceSubScores
from models.enums import NodeName
from models.reflection import ReflectionResult
from models.reports import (
    BusinessStrategyReport,
    InvestorPitchReport,
    ProductStrategyReport,
    ResearchReport,
    ValidationReport,
)


class ExecutionLogEntry(BaseModel):
    """
    One observability event, per Part 3 "Observability".

    A node typically produces at least two of these per visit ("started",
    "completed"), plus additional entries for routing decisions or
    loop-breaker activation. The UI's Agent Monitor page (Phase 7) renders
    GraphState.execution_logs directly.
    """

    node: NodeName
    event: str = Field(
        ...,
        description="e.g. 'started', 'completed', 'routed_back', "
        "'accepted_after_max_retries', 'failed'.",
    )
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duration_seconds: float | None = None
    confidence: float | None = None
    sub_scores: ConfidenceSubScores | None = None
    retry_count: int | None = None
    routing_decision: str | None = None
    message: str | None = None


class GraphState(BaseModel):
    """
    The full shared state of one VentureForge AI run.

    session_id exists because the judge's grounding sub-score needs to
    read "the relevant RAG Collection entries for the current session"
    (Part 3, Judge Model) - ChromaDB queries in Phase 3 will filter on
    this id so concurrent or historical sessions never bleed into each
    other's grounding checks.
    """

    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    startup_idea: str

    # --- Agent outputs (populated as the graph progresses) ---
    validation_report: ValidationReport | None = None
    research_report: ResearchReport | None = None
    product_strategy_report: ProductStrategyReport | None = None
    business_strategy_report: BusinessStrategyReport | None = None
    investor_pitch_report: InvestorPitchReport | None = None

    # --- Reflection history: every evaluation, not just the latest ---
    reflection_results: list[ReflectionResult] = Field(default_factory=list)

    # --- Loop-breaker bookkeeping: per-node retry counts, max 2 per Part 3 ---
    retry_counters: dict[NodeName, int] = Field(default_factory=dict)

    current_node: NodeName = NodeName.IDEA_VALIDATION
    execution_logs: list[ExecutionLogEntry] = Field(default_factory=list)

    version: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def new(cls, startup_idea: str) -> "GraphState":
        """Factory for the initial state of a fresh run."""
        return cls(startup_idea=startup_idea)

    def get_retry_count(self, node: NodeName) -> int:
        """Read-only accessor - never mutates, safe to call from anywhere."""
        return self.retry_counters.get(node, 0)

    def with_updates(self, **kwargs) -> "GraphState":
        """
        Return a new GraphState with `kwargs` applied, version incremented,
        and updated_at refreshed.

        Pydantic models here are treated as immutable: every state
        transition produces a new GraphState rather than mutating in
        place. This matches LangGraph's own preference for returning
        state updates from nodes, and it means execution_logs / version
        history can't be accidentally clobbered by aliasing.
        """
        kwargs.setdefault("updated_at", datetime.now(timezone.utc))
        kwargs["version"] = self.version + 1
        return self.model_copy(update=kwargs)

    def increment_retry(self, node: NodeName) -> "GraphState":
        """Return a new GraphState with `node`'s retry counter incremented by 1."""
        new_counters = dict(self.retry_counters)
        new_counters[node] = new_counters.get(node, 0) + 1
        return self.with_updates(retry_counters=new_counters)

    def with_log_entry(self, entry: ExecutionLogEntry) -> "GraphState":
        """Return a new GraphState with `entry` appended to execution_logs."""
        return self.with_updates(execution_logs=[*self.execution_logs, entry])

    def with_reflection_result(self, result: ReflectionResult) -> "GraphState":
        """Return a new GraphState with `result` appended to reflection_results."""
        return self.with_updates(reflection_results=[*self.reflection_results, result])