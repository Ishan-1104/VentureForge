"""
Shared base agent.

BaseAgent owns the mechanics every agent needs (load its system prompt,
call the wrapped Groq client, persist its output to Shared Memory,
handle revision mode), while each concrete agent only implements what
context it needs and how to phrase its task - never how to call an LLM
or talk to ChromaDB.

generate_fn is injectable specifically so each agent can be "tested
standalone" (Phase 4's requirement) against a fake LLM response, without
needing a real GROQ_API_KEY or network access.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar, Generic, Protocol, TypeVar

from pydantic import BaseModel

from memory.shared_memory import SharedMemoryStore
from models.enums import NodeName
from models.reports import BaseAgentReport
from models.state import GraphState
from tools.groq_client import generate_structured as default_generate_structured
from utils.logging import get_logger

logger = get_logger(__name__)

TReport = TypeVar("TReport", bound=BaseAgentReport)

_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


class GenerateStructuredFn(Protocol):
    """Shape of tools.groq_client.generate_structured, for dependency injection."""

    async def __call__(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[TReport],
        *,
        model_name: str | None = ...,
        temperature: float = ...,
    ) -> TReport: ...


class BaseAgent(ABC, Generic[TReport]):
    """
    Base class for all five content-producing agents.

    Subclasses set three class-level attributes and implement one method:
      node: NodeName              - which graph node this agent is.
      report_model: type[TReport] - the Pydantic schema it must return.
      prompt_filename: str        - which file in prompts/ is its system prompt.
      _build_user_prompt()        - constructs the task-specific user turn.
    """

    node: ClassVar[NodeName]
    report_model: ClassVar[type[BaseModel]]
    prompt_filename: ClassVar[str]

    def __init__(
        self,
        *,
        memory: SharedMemoryStore | None = None,
        generate_fn: GenerateStructuredFn | None = None,
    ) -> None:
        self._memory = memory or SharedMemoryStore()
        self._generate = generate_fn or default_generate_structured
        self._system_prompt = self._load_prompt()

    def _load_prompt(self) -> str:
        path = _PROMPTS_DIR / self.prompt_filename
        return path.read_text(encoding="utf-8")

    @abstractmethod
    async def _build_user_prompt(self, state: GraphState, critique: str | None) -> str:
        """
        Build the user-turn prompt for this agent's task.

        Implementations read whatever upstream context they need from
        `state` / Shared Memory. `critique` is non-None only in revision
        mode (Reflection routed back to this node); implementations
        should fold it in via `self._build_revision_block`.
        """
        raise NotImplementedError

    def _build_revision_block(self, prior: BaseModel | None, critique: str) -> str:
        """
        Standard "you are revising a previous attempt" block, shared by
        every agent so the revision-mode instruction stays worded
        consistently across all five prompts.
        """
        prior_json = prior.model_dump_json(indent=2) if prior is not None else "(no previous report found)"
        return (
            "\n\n---\nREVISION REQUIRED\n"
            f"Your previous report was:\n{prior_json}\n\n"
            f"Critique to address:\n{critique}\n\n"
            "Produce an improved report that directly addresses this critique. "
            "Do not simply repeat your previous answer.\n"
        )

    async def run(self, state: GraphState, critique: str | None = None) -> TReport:
        """
        Execute this agent once: build its prompt, call Groq for a
        structured report, persist that report to Shared Memory, and
        return it.

        Passing `critique` puts the agent in revision mode (Part 3:
        "if Reflection routes execution back to the same agent, it must
        improve its previous output using the structured critique, not
        generate an unrelated answer"). This method doesn't know *why*
        it's being called with a critique - that decision belongs to the
        Reflection Node (Phase 6), not to the agent.
        """
        user_prompt = await self._build_user_prompt(state, critique)
        report = await self._generate(
            system_prompt=self._system_prompt,
            user_prompt=user_prompt,
            output_model=self.report_model,
        )
        await self._memory.save_report(state.session_id, self.node, report)
        logger.info(
            "agent_run_completed",
            node=self.node.value,
            session_id=state.session_id,
            revision_mode=critique is not None,
        )
        return report