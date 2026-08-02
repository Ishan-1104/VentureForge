"""
Output contract for the Reflection Node's judge call.

ReflectionResult is produced by the judge model (a sixth, separate LLM
role - see Part 3 "Judge Model" in the spec), never by the agent whose
output is being graded. It is the only place authoritative confidence
scores exist in the system.
"""

from pydantic import BaseModel, Field, model_validator

from models.common import ConfidenceSubScores
from models.enums import GroundingBasis, NodeName

# v1 routing is deliberately one-hop-back only: a reflection checkpoint
# may only route to the single node it immediately follows, never further
# upstream. This map is the enforced source of truth for that rule - see
# Part 3 "Routing Policy" / "route_to scope" in the spec. Root-cause
# routing across the full agent chain is an explicitly documented v2
# LLM-router enhancement, not a v1 behavior.
ALLOWED_ROUTE_TARGETS: dict[NodeName, NodeName] = {
    NodeName.REFLECTION_POST_VALIDATION: NodeName.IDEA_VALIDATION,
    NodeName.REFLECTION_POST_PITCH: NodeName.INVESTOR_PITCH,
}


class ReflectionResult(BaseModel):
    """
    Result of one judge evaluation at one reflection checkpoint.

    A new ReflectionResult is produced every time the Reflection Node
    runs - including on retries after a routed-back revision - so the
    full evaluation history for a session is the list of these objects
    accumulated in GraphState.reflection_results, not just the latest one.
    """

    checkpoint: NodeName = Field(
        ...,
        description="Which reflection checkpoint produced this result "
        "(REFLECTION_POST_VALIDATION or REFLECTION_POST_PITCH).",
    )
    evaluated_node: NodeName = Field(
        ..., description="Which agent node's output this evaluation is grading."
    )
    passed: bool = Field(
        ..., description="Whether the output cleared the deterministic routing policy."
    )
    sub_scores: ConfidenceSubScores = Field(
        ..., description="The four judge-computed rubric sub-scores."
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Weighted total computed deterministically in code from sub_scores "
        "(completeness 40%, consistency 30%, specificity 20%, grounding 10%). "
        "Never set directly by the LLM.",
    )
    grounding_basis: GroundingBasis = Field(
        ...,
        description="Whether grounding was scored against real RAG documents or, "
        "for the pre-research Idea Validation checkpoint, general plausibility only.",
    )
    failed_checks: list[str] = Field(
        default_factory=list,
        description="Named checks that failed, e.g. 'missing_required_field:risks', "
        "'contradiction:pricing_vs_market_gap'.",
    )
    critique: str = Field(
        ..., description="Structured, actionable critique passed back to the agent on retry."
    )
    route_to: NodeName | None = Field(
        default=None,
        description="Node to route back to, or None if execution should continue forward. "
        "Constrained to ALLOWED_ROUTE_TARGETS[checkpoint] - see model_validator below.",
    )
    retry_count_at_evaluation: int = Field(
        ..., ge=0, description="Value of the node's retry counter at the time of this evaluation."
    )
    accepted_after_max_retries: bool = Field(
        default=False,
        description="True if this result represents the loop-breaker accepting an output "
        "on its third attempt despite not passing - see Part 3 'Loop Breaker'.",
    )

    @model_validator(mode="after")
    def _enforce_route_to_scope(self) -> "ReflectionResult":
        """
        Defense-in-depth for the v1 route_to scope rule.

        This validator makes an invalid route_to a schema error rather than
        a bug that only surfaces at graph-execution time. The actual
        decision of *whether* to route (based on confidence/threshold) is
        made in the Reflection Node's routing logic (Phase 6) - this
        validator only enforces *where* a route, if any, is allowed to go.
        """
        if self.route_to is not None:
            allowed_target = ALLOWED_ROUTE_TARGETS.get(self.checkpoint)
            if self.route_to != allowed_target:
                raise ValueError(
                    f"route_to={self.route_to!r} is out of scope for checkpoint "
                    f"{self.checkpoint!r}; v1 routing only allows "
                    f"{allowed_target!r} at this checkpoint."
                )
        return self

    
class JudgeAssessment(BaseModel):
    """
    Structured output of the judge's own LLM call (Phase 6).

    Intentionally a *smaller* schema than ReflectionResult: the judge
    produces only the four rubric sub-scores plus its qualitative
    findings. It never produces `confidence` (computed deterministically
    in code - workflow/rubric.py), `passed`, `route_to`, or any
    loop-breaker bookkeeping - those are routing decisions the
    deterministic policy in workflow/reflection.py makes, not the LLM.
    """

    sub_scores: ConfidenceSubScores = Field(
        ..., description="The four rubric sub-scores this judge call is responsible for."
    )
    failed_checks: list[str] = Field(
        default_factory=list,
        description="Named issues found, e.g. 'missing_required_field:risks', "
        "'contradiction:pricing_vs_market_gap'. Empty if none.",
    )
    critique: str = Field(
        ..., description="Specific, actionable critique the original agent could act on."
    )