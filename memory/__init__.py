"""
Persistence layer for VentureForge AI, backed by ChromaDB.

Contains two deliberately separate modules that must never be mixed:

  - shared_memory: structured Pydantic outputs from each agent
    (what previous agents concluded).
  - rag_store: raw retrieved Tavily documents (external evidence used
    to ground reasoning, and to compute the judge's grounding
    sub-score).

Both modules are built on top of the reliability wrapper from
utils/ (retry, backoff, timeout, logging) rather than calling
ChromaDB directly.
"""
