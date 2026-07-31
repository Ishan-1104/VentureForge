"""
Product & Technology Strategy Agent.

Per Part 3's Agent 3 responsibilities: "Do NOT call Tavily - use
knowledge already collected." This agent reads ValidationReport and
ResearchReport from Shared Memory and reasons entirely over those
structured conclusions - no search tool dependency at all.
"""

from typing import ClassVar

from agents.base import BaseAgent
from models.enums import NodeName
from models.reports import ProductStrategyReport, ResearchReport, ValidationReport
from models.state import GraphState


class ProductStrategyAgent(BaseAgent[ProductStrategyReport]):
    node: ClassVar[NodeName] = NodeName.PRODUCT_STRATEGY
    report_model: ClassVar[type[ProductStrategyReport]] = ProductStrategyReport
    prompt_filename: ClassVar[str] = "product_strategy_prompt.md"

    async def _build_user_prompt(self, state: GraphState, critique: str | None) -> str:
        validation = await self._memory.get_report(
            state.session_id, NodeName.IDEA_VALIDATION, ValidationReport
        )
        research = await self._memory.get_report(
            state.session_id, NodeName.MARKET_RESEARCH, ResearchReport
        )

        prompt = (
            f"Startup idea:\n{state.startup_idea}\n\n"
            f"Idea Validation report:\n"
            f"{validation.model_dump_json(indent=2) if validation else '(not found)'}\n\n"
            f"Market & Competitor Research report:\n"
            f"{research.model_dump_json(indent=2) if research else '(not found)'}\n"
        )

        if critique is not None:
            prior = await self._memory.get_report(
                state.session_id, self.node, ProductStrategyReport
            )
            prompt += self._build_revision_block(prior, critique)

        return prompt