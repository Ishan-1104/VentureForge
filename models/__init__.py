"""
Typed data contracts for VentureForge AI.

All Pydantic models live here: the five agent report schemas
(ValidationReport, ResearchReport, ProductStrategyReport,
BusinessStrategyReport, InvestorPitchReport), ReflectionResult, and
the shared graph state model. Every module in this project should be
able to import its data shape from here rather than re-declaring
fields ad hoc - this is what keeps the system's contracts explicit
and explainable in an interview setting.

Re-exported here so other packages can do e.g.
`from models import GraphState, ValidationReport` instead of reaching
into submodules directly.
"""

from models.common import (
    CompetitorProfile,
    ConfidenceSubScores,
    CustomerPersona,
    FinancialEstimate,
    RoadmapItem,
    SWOTAnalysis,
)
from models.enums import GroundingBasis, NodeName
from models.reflection import ALLOWED_ROUTE_TARGETS, ReflectionResult
from models.reports import (
    BaseAgentReport,
    BusinessStrategyReport,
    InvestorPitchReport,
    ProductStrategyReport,
    ResearchReport,
    ValidationReport,
)
from models.state import ExecutionLogEntry, GraphState

__all__ = [
    "CompetitorProfile", "ConfidenceSubScores", "CustomerPersona", "FinancialEstimate",
    "RoadmapItem", "SWOTAnalysis", "GroundingBasis", "NodeName", "ALLOWED_ROUTE_TARGETS",
    "ReflectionResult", "BaseAgentReport", "BusinessStrategyReport", "InvestorPitchReport",
    "ProductStrategyReport", "ResearchReport", "ValidationReport", "ExecutionLogEntry",
    "GraphState",
]