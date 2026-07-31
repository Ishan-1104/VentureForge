"""
Controlled vocabularies shared across models, workflow, and reflection.

Why this file exists: several parts of the system need to refer to "which
node" - the shared state's `current_node`, the per-node retry counters,
and a `ReflectionResult.route_to`. If each of those used raw strings,
nothing would stop a typo like "idea_valdiation" from silently creating a
new, never-visited graph node. Centralizing the node names as an Enum
means that mistake becomes a validation error instead of a silent bug.
"""

from enum import Enum


class NodeName(str, Enum):
    """
    Every node in the LangGraph workflow, in execution order.

    Inherits from `str` so these serialize as plain strings in Pydantic
    models, logs, and the Streamlit UI without extra conversion code,
    while still being a closed, validated set of values everywhere else.
    """

    IDEA_VALIDATION = "idea_validation"
    REFLECTION_POST_VALIDATION = "reflection_post_validation"
    MARKET_RESEARCH = "market_research"
    PRODUCT_STRATEGY = "product_strategy"
    BUSINESS_STRATEGY = "business_strategy"
    INVESTOR_PITCH = "investor_pitch"
    REFLECTION_POST_PITCH = "reflection_post_pitch"
    FINAL_REPORT = "final_report"


class GroundingBasis(str, Enum):
    """
    How the judge scored the grounding sub-score for a given evaluation.

    The spec calls out an explicit exception: Idea Validation runs before
    any Tavily research exists, so there is nothing in the RAG collection
    to check claims against yet. Rather than silently defaulting grounding
    to some number in that case, the judge records *which* basis it used -
    this enum is what makes that documented, not implicit.
    """

    RAG_COLLECTION = "rag_collection"
    GENERAL_PLAUSIBILITY_NO_RAG_YET = "general_plausibility_no_rag_yet"