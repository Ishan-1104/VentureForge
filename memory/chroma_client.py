"""
Dedicated ChromaDB wrapper (Rule 9).

Owns the one PersistentClient in the process and exposes a small async
CRUD surface used by shared_memory.py and rag_store.py. Neither of those
modules - nor any agent - touches the chromadb SDK directly; everything
goes through here, which is what makes retry/backoff/timeout/logging
(utils/reliability.py, Phase 2) apply uniformly to every Chroma call,
exactly as it does for Groq and Tavily.

The chromadb Python client is synchronous. Rather than change the
async-first reliability wrapper built in Phase 2, each sync call is
bridged onto a worker thread with asyncio.to_thread and then run through
call_with_reliability like any other external call.
"""

import asyncio
from functools import lru_cache
from typing import Any

import chromadb
from chromadb.api.models.Collection import Collection

from config.settings import get_settings
from utils.reliability import call_with_reliability


@lru_cache
def _get_client() -> chromadb.ClientAPI:
    """Process-wide PersistentClient singleton, backed by CHROMA_PERSIST_DIR."""
    settings = get_settings()
    return chromadb.PersistentClient(path=settings.chroma_persist_dir)


async def _reliable_chroma_call(operation: str, fn, *args, **kwargs) -> Any:
    """
    Run a synchronous chromadb call on a worker thread, through the same
    retry/backoff/timeout/logging wrapper every other external dependency
    uses.
    """

    async def _op() -> Any:
        return await asyncio.to_thread(fn, *args, **kwargs)

    return await call_with_reliability(_op, service_name="chromadb", operation=operation)


async def get_or_create_collection(name: str) -> Collection:
    """Get (or lazily create) a named collection, through the reliability wrapper."""
    return await _reliable_chroma_call(
        f"get_or_create_collection:{name}",
        _get_client().get_or_create_collection,
        name=name,
    )


async def upsert(
    collection: Collection,
    *,
    ids: list[str],
    documents: list[str] | None = None,
    metadatas: list[dict[str, Any]] | None = None,
    embeddings: list[list[float]] | None = None,
) -> None:
    """Upsert records into `collection`."""
    await _reliable_chroma_call(
        f"upsert:{collection.name}",
        collection.upsert,
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )


async def query(
    collection: Collection,
    *,
    query_texts: list[str] | None = None,
    query_embeddings: list[list[float]] | None = None,
    n_results: int = 5,
    where: dict[str, Any] | None = None,
) -> dict:
    """Semantic query against `collection`, optionally filtered by `where`."""
    return await _reliable_chroma_call(
        f"query:{collection.name}",
        collection.query,
        query_texts=query_texts,
        query_embeddings=query_embeddings,
        n_results=n_results,
        where=where,
    )


async def get(
    collection: Collection,
    *,
    ids: list[str] | None = None,
    where: dict[str, Any] | None = None,
) -> dict:
    """Exact-key or filtered fetch against `collection` (no similarity ranking)."""
    return await _reliable_chroma_call(
        f"get:{collection.name}",
        collection.get,
        ids=ids,
        where=where,
    )