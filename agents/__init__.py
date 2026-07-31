"""
Agent implementations for VentureForge AI.

Each agent in this package is a single-responsibility reasoning unit
(Idea Validation, Market Research, Product Strategy, Business Strategy,
Investor Pitch). Agents never call third-party APIs directly - all
LLM calls go through the wrapped Groq client (utils/) and all search
calls go through the wrapped Tavily client (tools/), per Rule 9.

Agents are built and tested standalone in Phase 4, before any
LangGraph wiring exists (Phase 5). This package intentionally has no
knowledge of the graph - it only knows how to read/write Shared
Memory and produce a structured Pydantic output.
"""
