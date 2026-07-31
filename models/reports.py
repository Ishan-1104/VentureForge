"""
Structured output contracts for the five content-producing agents.

Every agent in this system returns one of these models - never free text.
This is what makes downstream agents' reads reliable (Product Strategy
reads ResearchReport.market_gaps, not a paragraph it has to re-parse) and
what makes the Reflection judge's job well-defined (it grades a known
shape, not an arbitrary blob).

`BaseAgentReport` exists only to hold `self_assessment_note`, which every
agent produces per the spec. It is explicitly documented as non-
authoritative here so nothing downstream mistakes it for the judge's
confidence score.
"""

from pydantic import BaseModel, Field

from models.common import (
    CompetitorProfile,
    CustomerPersona,
    FinancialEstimate,
    RoadmapItem,
    SWOTAnalysis,
)


class BaseAgentReport(BaseModel):
    """
    Common fields shared by every agent report.

    self_assessment_note is a single sentence, written by the agent that
    produced the report, describing how confident its own reasoning
    felt. It is intentionally NOT a numeric score and is NOT the
    authoritative confidence value - that is computed independently by
    the judge model in the Reflection Node (see ReflectionResult). This
    field is only ever read by the judge as one input signal among
    several.
    """

    self_assessment_note: str = Field(
        ...,
        description="One sentence, written by the agent itself, on how confident its "
        "reasoning felt. Non-authoritative - input to the judge, not the final score.",
    )


class ValidationReport(BaseAgentReport):
    """Output of the Idea Validation Agent."""

    feasibility_verdict: str = Field(
        ...,
        description="Agent's overall verdict, e.g. 'feasible', "
        "'feasible with changes', 'not feasible'.",
    )
    reasoning: str = Field(
        ..., description="Explanation of why the idea received this verdict."
    )
    risks: list[str] = Field(default_factory=list, description="Identified risks.")
    strengths: list[str] = Field(default_factory=list, description="Identified strengths.")
    suggested_improvements: list[str] = Field(
        default_factory=list, description="Concrete suggestions to strengthen the idea."
    )


class ResearchReport(BaseAgentReport):
    """
    Output of the Market & Competitor Research Agent.

    Note what is NOT here: raw Tavily search results. Those are written
    directly to the RAG collection by the agent (Phase 3/4), not carried
    in this report. This model only holds the agent's *conclusions* -
    keeping Shared Memory (conclusions) and RAG (raw evidence) separate
    is a first-class architectural rule, not just a storage detail.
    """

    market_overview: str = Field(..., description="Summary of the overall market landscape.")
    market_trends: list[str] = Field(default_factory=list)
    competitors: list[CompetitorProfile] = Field(default_factory=list)
    swot: SWOTAnalysis = Field(..., description="SWOT analysis for the proposed startup.")
    market_gaps: list[str] = Field(
        default_factory=list, description="Identified gaps the startup could exploit."
    )
    sources: list[str] = Field(
        default_factory=list,
        description="URLs of sources used, so market claims stay traceable to evidence.",
    )


class ProductStrategyReport(BaseAgentReport):
    """
    Output of the Product & Technology Strategy Agent.

    This agent never calls Tavily - it reasons over ValidationReport and
    ResearchReport already sitting in Shared Memory. There is no field
    here for citations because this report synthesizes prior structured
    conclusions, not new external evidence.
    """

    customer_personas: list[CustomerPersona] = Field(default_factory=list)
    mvp_description: str = Field(..., description="Description of the minimum viable product.")
    key_features: list[str] = Field(default_factory=list)
    roadmap: list[RoadmapItem] = Field(default_factory=list)
    tech_stack: list[str] = Field(
        default_factory=list, description="Recommended technologies, with rationale inline."
    )
    ui_recommendations: list[str] = Field(default_factory=list)


class BusinessStrategyReport(BaseAgentReport):
    """Output of the Business Strategy Agent."""

    pricing_model: str = Field(..., description="Recommended pricing approach.")
    revenue_streams: list[str] = Field(default_factory=list)
    financial_estimate: FinancialEstimate = Field(...)
    marketing_plan: list[str] = Field(default_factory=list)
    go_to_market_strategy: str = Field(..., description="How the startup reaches first customers.")


class InvestorPitchReport(BaseAgentReport):
    """
    Output of the Investor Pitch Agent - the final synthesis node.

    This agent reads every previous structured output (Validation,
    Research, Product Strategy, Business Strategy) from Shared Memory to
    produce the final investor-facing narrative. It is the only agent
    with visibility into all four prior reports at once.
    """

    executive_summary: str = Field(...)
    startup_overview: str = Field(...)
    investment_opportunity: str = Field(
        ..., description="Why this is an attractive investment, synthesized from prior reports."
    )
    funding_ask: str = Field(..., description="What is being asked of investors and why.")
    pitch_narrative: str = Field(
        ..., description="The investor pitch itself, written for a reader, not a bullet dump."
    )
    final_business_plan_summary: str = Field(
        ..., description="Condensed end-to-end business plan summary."
    )