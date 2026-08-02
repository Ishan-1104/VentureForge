"""
LangGraph graph assembly - the heart of the application (Rule 10).

build_graph() defines node and edge structure ONLY; all node behavior
lives in workflow/nodes.py and all routing decisions live in
workflow/routing.py. Streamlit (Phase 7) will only ever call
run_workflow() - it never touches graph topology or routing logic
itself, keeping orchestration centralized here as the spec requires.

Phase 5 scope: a genuinely complete, working linear graph over the five
real agents plus a Final Report node. There is no reflection node or
conditional edge yet (Rule 3: no dummy logic standing in for the judge
model, which doesn't exist until Phase 6). The two straight edges below
(idea_validation -> market_research, investor_pitch -> final_report)
are explicitly commented as exactly where Phase 6 will insert
REFLECTION_POST_VALIDATION / REFLECTION_POST_PITCH as conditional
edges - those NodeName values already exist (Phase 2) and their allowed
route_to targets are already locked in by
models.reflection.ALLOWED_ROUTE_TARGETS, so Phase 6 only adds two new
nodes and replaces two edges; it does not restructure anything below.
"""

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from models.enums import NodeName
from models.state import GraphState
from workflow.nodes import AgentBundle, WorkflowNodes
from workflow.routing import route_after_reflection_post_pitch, route_after_reflection_post_validation


def build_graph(agents: AgentBundle | None = None) -> CompiledStateGraph:
    """
    Construct and compile the VentureForge AI workflow graph.

    `agents` defaults to a bundle of real agents (real Groq/Tavily
    calls); tests pass an AgentBundle built from dependency-injected
    fake agents instead, so the full graph can be exercised without
    network access - the same pattern each agent already supports
    individually (Phase 4).
    """
    nodes = WorkflowNodes(agents or AgentBundle.default())
    graph = StateGraph(GraphState)

    graph.add_node(NodeName.IDEA_VALIDATION.value, nodes.idea_validation)
    graph.add_node(NodeName.REFLECTION_POST_VALIDATION.value, nodes.reflection_post_validation)
    graph.add_node(NodeName.MARKET_RESEARCH.value, nodes.market_research)
    graph.add_node(NodeName.PRODUCT_STRATEGY.value, nodes.product_strategy)
    graph.add_node(NodeName.BUSINESS_STRATEGY.value, nodes.business_strategy)
    graph.add_node(NodeName.INVESTOR_PITCH.value, nodes.investor_pitch)
    graph.add_node(NodeName.REFLECTION_POST_PITCH.value, nodes.reflection_post_pitch)
    graph.add_node(NodeName.FINAL_REPORT.value, nodes.final_report)

    graph.add_edge(START, NodeName.IDEA_VALIDATION.value)
    graph.add_edge(NodeName.IDEA_VALIDATION.value, NodeName.REFLECTION_POST_VALIDATION.value)

    graph.add_conditional_edges(
        NodeName.REFLECTION_POST_VALIDATION.value,
        route_after_reflection_post_validation,
        {"continue": NodeName.MARKET_RESEARCH.value, "retry": NodeName.IDEA_VALIDATION.value},
    )

    graph.add_edge(NodeName.MARKET_RESEARCH.value, NodeName.PRODUCT_STRATEGY.value)
    graph.add_edge(NodeName.PRODUCT_STRATEGY.value, NodeName.BUSINESS_STRATEGY.value)
    graph.add_edge(NodeName.BUSINESS_STRATEGY.value, NodeName.INVESTOR_PITCH.value)
    graph.add_edge(NodeName.INVESTOR_PITCH.value, NodeName.REFLECTION_POST_PITCH.value)

    graph.add_conditional_edges(
        NodeName.REFLECTION_POST_PITCH.value,
        route_after_reflection_post_pitch,
        {"continue": NodeName.FINAL_REPORT.value, "retry": NodeName.INVESTOR_PITCH.value},
    )

    graph.add_edge(NodeName.FINAL_REPORT.value, END)

    return graph.compile()


async def run_workflow(startup_idea: str, agents: AgentBundle | None = None) -> GraphState:
    """
    Run one full VentureForge AI session end-to-end and return the final
    GraphState.

    This is the only entry point Streamlit (Phase 7) needs - it hands in
    a startup idea string and gets back a fully populated GraphState (or
    an exception, per Part 3 Reliability: Groq failures propagate rather
    than being swallowed here - Streamlit is expected to catch
    ExternalServiceError around this call and display it without
    crashing).
    """
    compiled = build_graph(agents)
    initial_state = GraphState.new(startup_idea=startup_idea)
    final_state_dict = await compiled.ainvoke(initial_state)
    return GraphState.model_validate(final_state_dict)