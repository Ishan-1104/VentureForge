"""
Dedicated Groq wrapper (Rule 9).

Every LLM call in this system - the five content agents and, in Phase 6,
the judge - goes through generate_structured() here. No agent constructs
a ChatGroq client or imports langchain_groq directly.

Structured output (Part 3: "Structured Pydantic output" for every agent)
is produced via langchain_groq's with_structured_output(), which
constrains the model to a given Pydantic schema and returns a validated
instance directly - there is no manual "ask for JSON and hope" parsing
here.

Per Part 3 "Reliability": "Groq failure (including judge calls) -> raise
a typed exception, graph catches it, error displayed in UI, no crash."
This module does NOT catch the ExternalServiceError raised by
call_with_reliability - it lets it propagate, unlike tavily_client.py,
which deliberately does catch and degrade. That split is intentional,
not an oversight - see tools/tavily_client.py's docstring for the
contrast.
"""

from functools import lru_cache
from typing import TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel

from config.settings import get_settings
from utils.reliability import call_with_reliability

T = TypeVar("T", bound=BaseModel)


@lru_cache
def _get_chat_model(model_name: str, temperature: float) -> ChatGroq:
    """
    Cached ChatGroq instance per (model_name, temperature).

    Cached rather than constructed per call because agents call this
    repeatedly with the same model/temperature; caching avoids
    re-establishing client configuration on every single LLM call.
    Different (model_name, temperature) pairs get independent cached
    instances - this is what lets groq_model and groq_judge_model
    (Phase 6) coexist as genuinely separate configurations, per
    Settings' documented rationale for keeping them separate.
    """
    settings = get_settings()
    return ChatGroq(model=model_name, api_key=settings.groq_api_key, temperature=temperature)


async def generate_structured(
    system_prompt: str,
    user_prompt: str,
    output_model: type[T],
    *,
    model_name: str | None = None,
    temperature: float = 0.3,
) -> T:
    """
    Call Groq with a system/user prompt pair and return a validated
    instance of `output_model`.

    Args:
        system_prompt: the agent's (or judge's) role/instructions.
        user_prompt: the specific task/context for this call.
        output_model: a Pydantic model class - the LLM's response is
            constrained to this schema via with_structured_output.
        model_name: overrides Settings.groq_model; the judge (Phase 6)
            passes Settings.groq_judge_model here instead.
        temperature: lower for the judge (consistency matters more than
            variety when grading), left agent-configurable here.

    Raises:
        ExternalServiceError: if every retry attempt fails. Callers do
        not need to catch anything more specific than that.
    """
    settings = get_settings()
    resolved_model_name = model_name or settings.groq_model
    chat_model = _get_chat_model(resolved_model_name, temperature)
    structured_model = chat_model.with_structured_output(output_model, method="json_schema")

    async def _op() -> T:
        result = await structured_model.ainvoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        if isinstance(result, output_model):
            return result
        return output_model.model_validate(result)

    return await call_with_reliability(
        _op,
        service_name="groq",
        operation=f"structured_output:{output_model.__name__}",
    )