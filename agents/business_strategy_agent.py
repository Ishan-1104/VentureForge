"""
Business Strategy Agent.

Reads ValidationReport, ResearchReport, and ProductStrategyReport from
Shared Memory - pricing and go-to-market strategy need the market
context from Research and the MVP/personas from Product Strategy to be
coherent rather than generic. No Tavily access.
"""

from typing import ClassVar

from agents.base import BaseAgent
from models.enums import NodeName
from models.reports import (
    BusinessStrategyReport,
    ProductStrategyReport,
    ResearchReport,
    ValidationReport,
)
from models.state import GraphState


class BusinessStrategyAgent(BaseAgent[BusinessStrategyReport]):
    node: ClassVar[NodeName] = NodeName.BUSINESS_STRATEGY
    report_model: ClassVar[type[BusinessStrategyReport]] = BusinessStrategyReport
    prompt_filename: ClassVar[str] = "business_strategy_prompt.md"

    async def _build_user_prompt(self, state: GraphState, critique: str | None) -> str:
        validation = await self._memory.get_report(
            state.session_id, NodeName.IDEA_VALIDATION, ValidationReport
        )
        research = await self._memory.get_report(
            state.session_id, NodeName.MARKET_RESEARCH, ResearchReport
        )
        product_strategy = await self._memory.get_report(
            state.session_id, NodeName.PRODUCT_STRATEGY, ProductStrategyReport
        )

        prompt = (
            f"Startup idea:\n{state.startup_idea}\n\n"
            f"Idea Validation report:\n"
            f"{validation.model_dump_json(indent=2) if validation else '(not found)'}\n\n"
            f"Market & Competitor Research report:\n"
            f"{research.model_dump_json(indent=2) if research else '(not found)'}\n\n"
            f"Product & Technology Strategy report:\n"
            f"{product_strategy.model_dump_json(indent=2) if product_strategy else '(not found)'}\n"
        )

        if critique is not None:
            prior = await self._memory.get_report(
                state.session_id, self.node, BusinessStrategyReport
            )
            prompt += self._build_revision_block(prior, critique)

        return prompt