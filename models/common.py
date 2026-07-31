"""
Shared sub-models used by more than one report schema.

Why this file exists: several structured shapes (a competitor profile, a
SWOT grid, a customer persona) are naturally reused by more than one
agent's output. Declaring them once here - instead of redefining a
near-identical inline shape inside each report - keeps the report models
in reports.py focused on *what each agent contributes*, not on repeating
sub-structure. This is the same DRY principle Rule 8 asks for at the
architecture level.
"""

from pydantic import BaseModel, Field


class CompetitorProfile(BaseModel):
    """A single competitor identified during market research."""

    name: str = Field(..., description="Competitor name.")
    description: str = Field(
        ..., description="What the competitor does and how they position themselves."
    )
    strengths: list[str] = Field(
        default_factory=list, description="Where this competitor is strong."
    )
    weaknesses: list[str] = Field(
        default_factory=list, description="Where this competitor is exploitable."
    )


class SWOTAnalysis(BaseModel):
    """Standard SWOT grid produced during market research."""

    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    opportunities: list[str] = Field(default_factory=list)
    threats: list[str] = Field(default_factory=list)


class CustomerPersona(BaseModel):
    """A target customer persona produced during product strategy."""

    name: str = Field(..., description="Short persona label, e.g. 'Data-Driven Coach Dana'.")
    description: str = Field(..., description="Who this persona is and their context.")
    needs: list[str] = Field(default_factory=list)
    pain_points: list[str] = Field(default_factory=list)


class RoadmapItem(BaseModel):
    """A single milestone in the product roadmap."""

    milestone: str = Field(..., description="Name of the milestone, e.g. 'MVP Launch'.")
    description: str = Field(..., description="What ships in this milestone.")
    timeframe: str = Field(
        ..., description="Relative or approximate timeframe, e.g. 'Month 1-2'."
    )


class FinancialEstimate(BaseModel):
    """Rough financial projection produced during business strategy."""

    projected_revenue_year_1: str = Field(
        ..., description="Order-of-magnitude estimate with reasoning, not a precise forecast."
    )
    projected_costs_year_1: str = Field(
        ..., description="Order-of-magnitude estimate with reasoning, not a precise forecast."
    )
    break_even_estimate: str = Field(
        ..., description="Rough timeframe or condition for break-even."
    )
    assumptions: list[str] = Field(
        default_factory=list,
        description="Explicit assumptions behind the estimate, since numbers without "
        "assumptions are not explainable in an interview or to an investor.",
    )


class ConfidenceSubScores(BaseModel):
    """
    The four rubric sub-scores produced by the judge model.

    Deliberately a plain data container with no computed "total" property:
    the spec requires the weighted total to come from "a small deterministic
    function (in code, not left to the LLM)". Keeping that function
    separate (in the Reflection Node, Phase 6) rather than as a method on
    this model keeps this class pure data - the weighting logic can be
    unit-tested and changed without touching the schema.

    Each sub-score is a 0.0-1.0 float scored by the judge, not by the
    agent whose output is being judged.
    """

    completeness: float = Field(..., ge=0.0, le=1.0)
    consistency: float = Field(..., ge=0.0, le=1.0)
    specificity: float = Field(..., ge=0.0, le=1.0)
    grounding: float = Field(..., ge=0.0, le=1.0)