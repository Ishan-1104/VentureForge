"""
Test suite for VentureForge AI.

Phase 8 exercises reliability paths deliberately: forced low-confidence
outputs, retry-limit enforcement, the loop breaker, simulated
Groq/Tavily/judge failures, and the grounding exception path when the
RAG collection is still empty.
"""
