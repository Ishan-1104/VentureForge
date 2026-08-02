"""
Reflection Node.

This is the sixth LLM role (the judge) plus the deterministic policy
around it, per Part 3's "Judge Model", "Confidence Rubric", "Routing
Policy", and "Loop Breaker" sections. ReflectionNode.evaluate() is
called at both checkpoints; which checkpoint it's running as is passed
in as an argument, and models.reflection.ALLOWED_ROUTE_TARGETS is the
single source of truth for which node each checkpoint evaluates and may
route back to.

The judge's Groq call is isolated behind the same
tools.groq_client.generate_structured every content agent uses, and
`generate_fn` / `rag_store` are constructor-injectable for standalone
testing without a real GROQ_API_KEY or network access.
"""

from pathlib import Path

from agents.base import GenerateStructuredFn
from config.settings import get_settings
from memory.rag_store import RagStore
from models.common import ConfidenceSubScores
from models.enums import GroundingBasis, NodeName
from models.reflection import ALLOWED_ROUTE_TARGETS, JudgeAssessment, ReflectionResult
from models.state import NODE_REPORT_FIELD, ExecutionLogEntry, GraphState
from tools.groq_client import generate_structured as default_generate_structured
from utils.exceptions import ExternalServiceError
from utils.logging import get_logger
from workflow.rubric import compute_confidence

logger = get_logger(__name__)

_JUDGE_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "judge_prompt.md"


class ReflectionNode:
    """Runs one judge evaluation and returns the resulting GraphState update."""

    def __init__(
        self,
        *,
        rag_store: RagStore | None = None,
        generate_fn: GenerateStructuredFn | None = None,
    ) -> None:
        self._rag = rag_store or RagStore()
        self._generate = generate_fn or default_generate_structured
        self._judge_prompt = _JUDGE_PROMPT_PATH.read_text(encoding="utf-8")

    async def _run_judge(self, user_prompt: str) -> JudgeAssessment:
        """
        Call the judge model. Per Part 3 Reliability: "If the judge call
        itself fails after retries, treat it as a reflection failure and
        route back per the loop breaker rules - do not crash the graph."
        So unlike content agents (which let ExternalServiceError
        propagate and stop the graph), a judge failure here is converted
        into a synthetic failing JudgeAssessment, which then flows
        through the exact same deterministic pass/fail/loop-breaker
        logic as a real low-quality result. The graph never sees the
        exception.
        """
        settings = get_settings()
        try:
            return await self._generate(
                system_prompt=self._judge_prompt,
                user_prompt=user_prompt,
                output_model=JudgeAssessment,
                model_name=settings.groq_judge_model,
                temperature=0.1,
            )
        except ExternalServiceError as exc:
            logger.warning("judge_call_failed_treated_as_reflection_failure", error=str(exc))
            return JudgeAssessment(
                sub_scores=ConfidenceSubScores(
                    completeness=0.0, consistency=0.0, specificity=0.0, grounding=0.0
                ),
                failed_checks=["judge_call_failed"],
                critique=(
                    f"The automated review process failed due to a technical error ({exc}). "
                    "Treat this as an incomplete review, not confirmation of quality - "
                    "revisit your previous output for completeness and specificity, "
                    "and resubmit."
                ),
            )

    def _build_judge_user_prompt(
        self, state: GraphState, report, grounding_basis: GroundingBasis, rag_context: str
    ) -> str:
        prompt = (
            f"Startup idea:\n{state.startup_idea}\n\n"
            f"Report under review ({report.__class__.__name__}):\n"
            f"{report.model_dump_json(indent=2)}\n\n"
            f"Agent's own self-assessment note (non-authoritative signal only):\n"
            f"{report.self_assessment_note}\n\n"
        )
        if grounding_basis is GroundingBasis.RAG_COLLECTION:
            prompt += (
                "Relevant retrieved research evidence, for grounding checks:\n"
                f"{rag_context or '(no closely relevant documents found)'}\n"
            )
        else:
            prompt += (
                "No research evidence exists yet at this checkpoint - this report was "
                "produced before Market Research ran. Score grounding against general "
                "plausibility only; do not penalize it for lacking citations it had no "
                "way to have.\n"
            )
        return prompt

    async def evaluate(self, state: GraphState, *, checkpoint: NodeName) -> dict:
        """Run one full Reflection evaluation for `checkpoint` and return the GraphState update dict."""
        settings = get_settings()
        evaluated_node = ALLOWED_ROUTE_TARGETS[checkpoint]
        report_field = NODE_REPORT_FIELD[evaluated_node]
        report = getattr(state, report_field)
        if report is None:
            raise RuntimeError(
                f"Reflection checkpoint {checkpoint.value} ran before "
                f"{evaluated_node.value} produced a report; graph is misconfigured."
            )

        has_rag = await self._rag.has_documents(state.session_id)
        grounding_basis = (
            GroundingBasis.RAG_COLLECTION if has_rag else GroundingBasis.GENERAL_PLAUSIBILITY_NO_RAG_YET
        )
        rag_context = ""
        if has_rag:
            relevant_docs = await self._rag.query_relevant(
                state.session_id, report.model_dump_json(), n_results=5
            )
            rag_context = "\n\n".join(
                f"Source: {doc['metadata'].get('source', 'unknown')}\n{doc['document']}"
                for doc in relevant_docs
            )

        user_prompt = self._build_judge_user_prompt(state, report, grounding_basis, rag_context)
        assessment = await self._run_judge(user_prompt)

        confidence = compute_confidence(assessment.sub_scores)
        retry_count = state.get_retry_count(evaluated_node)

        # Deterministic Routing Policy (Part 3): confidence below
        # threshold OR any named failed check -> fail. No LLM involved
        # in this decision at all (Rule 11).
        passed = confidence >= settings.confidence_threshold and not assessment.failed_checks

        route_to: NodeName | None = None
        accepted_after_max_retries = False
        if not passed:
            if retry_count < settings.max_node_retries:
                route_to = ALLOWED_ROUTE_TARGETS[checkpoint]
            else:
                # Loop breaker: third attempt still failed - accept and
                # move on rather than looping forever.
                accepted_after_max_retries = True

        result = ReflectionResult(
            checkpoint=checkpoint,
            evaluated_node=evaluated_node,
            passed=passed,
            sub_scores=assessment.sub_scores,
            confidence=confidence,
            grounding_basis=grounding_basis,
            failed_checks=assessment.failed_checks,
            critique=assessment.critique,
            route_to=route_to,
            retry_count_at_evaluation=retry_count,
            accepted_after_max_retries=accepted_after_max_retries,
        )

        if route_to is not None:
            log_event = "routed_back"
        elif accepted_after_max_retries:
            log_event = "accepted_after_max_retries"
        else:
            log_event = "passed"

        log_entry = ExecutionLogEntry(
            node=checkpoint,
            event=log_event,
            confidence=confidence,
            sub_scores=assessment.sub_scores,
            retry_count=retry_count,
            routing_decision=(route_to.value if route_to is not None else "continue"),
            message=result.critique,
        )
        logger.info(
            "reflection_evaluated",
            checkpoint=checkpoint.value,
            session_id=state.session_id,
            confidence=confidence,
            passed=passed,
            route_to=(route_to.value if route_to is not None else None),
            accepted_after_max_retries=accepted_after_max_retries,
        )

        updates: dict = {
            "reflection_results": [*state.reflection_results, result],
            "execution_logs": [*state.execution_logs, log_entry],
            "current_node": checkpoint,
        }
        if route_to is not None:
            new_retry_counters = dict(state.retry_counters)
            new_retry_counters[evaluated_node] = new_retry_counters.get(evaluated_node, 0) + 1
            updates["retry_counters"] = new_retry_counters

        new_state = state.with_updates(**updates)
        return new_state.model_dump()