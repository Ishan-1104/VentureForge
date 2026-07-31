"""
RAG Store: retrieved Tavily documents, used to ground future reasoning.

Unlike shared_memory.py, this collection exists specifically for semantic
retrieval - "the relevant RAG Collection entries for the current session"
is exactly what the Reflection judge's grounding sub-score needs (Part 3,
"Judge Model"), and it's what lets downstream agents pull supporting
evidence rather than just prior agents' conclusions. Documents are added
without precomputed embeddings, so ChromaDB's default embedding function
computes real semantic embeddings over the document text - unlike Shared
Memory, that cost is worth paying here because similarity search is the
entire point of this collection.
"""

import uuid
from typing import Any

from memory.chroma_client import get as chroma_get
from memory.chroma_client import get_or_create_collection, query as chroma_query, upsert
from config.settings import get_settings
from utils.logging import get_logger

logger = get_logger(__name__)


class RagStore:
    """Write raw research documents and retrieve the most relevant ones per session."""

    def __init__(self) -> None:
        self._settings = get_settings()

    async def add_documents(
        self,
        session_id: str,
        documents: list[str],
        sources: list[str],
        extra_metadata: dict[str, Any] | None = None,
    ) -> list[str]:
        """
        Store raw retrieved text (e.g. Tavily search result snippets) for
        this session. Returns the generated ids, mainly useful for logging
        or tests.

        `sources` must be the same length as `documents` - the URL each
        document came from - so grounding checks and any future UI
        citations can trace a claim back to where it was found. This is
        also what Part 3's "every market fact should be traceable to a
        retrieved source" is enforced by, at the storage layer.
        """
        if len(documents) != len(sources):
            raise ValueError("documents and sources must be the same length")
        if not documents:
            return []

        collection = await get_or_create_collection(self._settings.chroma_rag_collection)
        ids = [str(uuid.uuid4()) for _ in documents]
        metadatas = [
            {"session_id": session_id, "source": source, **(extra_metadata or {})}
            for source in sources
        ]
        await upsert(collection, ids=ids, documents=documents, metadatas=metadatas)
        logger.info("rag_documents_added", session_id=session_id, count=len(documents))
        return ids

    async def query_relevant(
        self, session_id: str, query_text: str, n_results: int = 5
    ) -> list[dict]:
        """
        Return up to `n_results` documents most semantically relevant to
        `query_text`, restricted to this session via a metadata filter -
        so one user's run never leaks evidence into another's grounding
        check or another agent's context.

        Used both by downstream content agents wanting grounded evidence
        and by the Reflection judge's grounding sub-score.
        """
        collection = await get_or_create_collection(self._settings.chroma_rag_collection)
        result = await chroma_query(
            collection,
            query_texts=[query_text],
            n_results=n_results,
            where={"session_id": session_id},
        )
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        return [
            {"document": doc, "metadata": meta, "distance": dist}
            for doc, meta, dist in zip(documents, metadatas, distances)
        ]

    async def has_documents(self, session_id: str) -> bool:
        """
        Whether any RAG documents exist yet for this session.

        The Reflection judge calls this before scoring grounding. If it
        returns False - true at the Idea Validation checkpoint, which
        runs before Market Research ever executes - grounding falls back
        to general plausibility per Part 3's documented exception,
        instead of semantically querying an empty collection and
        silently producing a meaningless near-zero score.
        """
        collection = await get_or_create_collection(self._settings.chroma_rag_collection)
        result = await chroma_get(collection, where={"session_id": session_id})
        return bool(result.get("ids"))