"""
LangGraph orchestration for VentureForge AI.

This package is the single source of truth for control flow: node
order, conditional edges, and routing decisions. Per Rule 10,
orchestration logic must never leak into Streamlit (ui/) or into the
agents themselves (agents/) - both of those layers are orchestration-
unaware by design.

Built in Phase 5 (graph structure and edges) and completed in
Phase 6 (Reflection node attached, conditional routing made live).
"""
