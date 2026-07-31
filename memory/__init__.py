"""
Persistence layer for VentureForge AI, backed by ChromaDB.

Contains two deliberately separate modules that must never be mixed:

  - shared_memory: structured Pydantic outputs from each agent
    (what previous agents concluded) - retrieved by exact key.
  - rag_store: raw retrieved Tavily documents (external evidence used
    to ground reasoning, and to compute the judge's grounding
    sub-score) - retrieved by semantic similarity.

Both modules are built on top of chroma_client.py, the dedicated
ChromaDB wrapper (Rule 9), which is in turn built on the reliability
wrapper from utils/ (retry, backoff, timeout, logging).
"""

from memory.rag_store import RagStore
from memory.shared_memory import SharedMemoryStore

__all__ = ["RagStore", "SharedMemoryStore"]