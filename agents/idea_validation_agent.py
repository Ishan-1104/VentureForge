"""
Idea Validation Agent - the first node in the workflow.

No upstream reports to read (it's first), no Tavily access (that's the
next agent's job per Part 3's Agent 1 responsibilities). Its only inputs
are the raw startup idea and, on revision, its own previous attempt plus
the Reflection critique.
"""

from typing import ClassVar

from agents.base import BaseAgent
from models.enums import NodeName
from models.reports import ValidationReport
from models.state import GraphState


class IdeaValidationAgent(BaseAgent[ValidationReport]):
    node: ClassVar[NodeName] = NodeName.IDEA_VALIDATION
    report_model: ClassVar[type[ValidationReport]] = ValidationReport
    prompt_filename: ClassVar[str] = "idea_validation_prompt.md"

    async def _build_user_prompt(self, state: GraphState, critique: str | None) -> str:
        prompt = f"Startup idea:\n{state.startup_idea}\n"

        if critique is not None:
            prior = await self._memory.get_report(state.session_id, self.node, ValidationReport)
            prompt += self._build_revision_block(prior, critique)

        return prompt