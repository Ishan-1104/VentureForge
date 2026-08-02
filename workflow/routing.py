"""
Routing decisions for the LangGraph workflow.

Per Rule 10, this is where "should we retry or continue" logic lives -
never in agents/, never in ui/.

pending_critique is genuinely functional today, not a placeholder: it
reads state.reflection_results and returns a critique whenever the most
recent ReflectionResult routed back to the given node. In Phase 5,
reflection_results is always empty (no Reflection Node exists yet to
populate it), so this correctly and honestly returns None every time -
that's real behavior following from real (empty) state, not hardcoded
dummy logic. It needs no changes once Phase 6 starts producing real
ReflectionResults.

There are no router functions here yet for the two reflection
checkpoints - Rule 3 forbids writing a routing function whose decision
logic doesn't exist yet (e.g. one hardcoded to always return "continue").
Those routers, and the conditional edges that use them, are added in
Phase 6 once the judge model - their real dependency - exists.
"""

from models.enums import NodeName
from models.state import GraphState


def pending_critique(state: GraphState, node: NodeName) -> str | None:
    """
    Return the critique to feed `node`'s agent this run, if the most
    recently produced ReflectionResult routed back to `node` - i.e. this
    execution is a revision, not a fresh run. Returns None otherwise
    (including: always, in Phase 5, since reflection_results is empty).
    """
    if not state.reflection_results:
        return None
    latest = state.reflection_results[-1]
    if latest.route_to == node:
        return latest.critique
    return None

def _route_after_reflection(state: GraphState) -> str:
    """
    Shared decision logic for both reflection checkpoints: read the most
    recent ReflectionResult and translate its route_to into the edge
    label LangGraph's conditional-edge path_map expects.
    """
    latest = state.reflection_results[-1]
    return "retry" if latest.route_to is not None else "continue"


def route_after_reflection_post_validation(state: GraphState) -> str:
    return _route_after_reflection(state)


def route_after_reflection_post_pitch(state: GraphState) -> str:
    """Same rule as route_after_reflection_post_validation, for the second checkpoint."""
    return _route_after_reflection(state)