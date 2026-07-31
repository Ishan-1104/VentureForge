"""
Investor Pitch Agent - the final synthesis node.

Per Part 3's Agent 5 responsibilities: "read every previous structured
output." This is the only agent that reads all four prior reports at
once.
"""

from typing import ClassVar

from agents.base import BaseAgent
from models.enums import NodeName
from models.reports import (
    BusinessStrategyReport,
    InvestorPitchReport,
    ProductStrategyReport,
    ResearchReport,
    ValidationReport,
)
from models.state import GraphState


class InvestorPitchAgent(BaseAgent[InvestorPitchReport]):
    node: ClassVar[NodeName] = NodeName.INVESTOR_PITCH
    report_model: ClassVar[type[InvestorPitchReport]] = InvestorPitchReport
    prompt_filename: ClassVar[str] = "investor_pitch_prompt.md"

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
        business_strategy = await self._memory.get_report(
            state.session_id, NodeName.BUSINESS_STRATEGY, BusinessStrategyReport
        )

        prompt = (
            f"Startup idea:\n{state.startup_idea}\n\n"
            f"Idea Validation report:\n"
            f"{validation.model_dump_json(indent=2) if validation else '(not found)'}\n\n"
            f"Market & Competitor Research report:\n"
            f"{research.model_dump_json(indent=2) if research else '(not found)'}\n\n"
            f"Product & Technology Strategy report:\n"
            f"{product_strategy.model_dump_json(indent=2) if product_strategy else '(not found)'}\n\n"
            f"Business Strategy report:\n"
            f"{business_strategy.model_dump_json(indent=2) if business_strategy else '(not found)'}\n"
        )

        if critique is not None:
            prior = await self._memory.get_report(
                state.session_id, self.node, InvestorPitchReport
            )
            prompt += self._build_revision_block(prior, critique)

        return prompt