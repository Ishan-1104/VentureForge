"""
Shared Memory: structured Pydantic agent outputs.

Stores what previous agents concluded (Part 3: "Shared Memory stores
structured Pydantic outputs ... Not retrieval."). Every write is looked
up later by an exact key (session_id + node), never by semantic
similarity - so, unlike rag_store.py, this module deliberately does NOT
use ChromaDB's embedding machinery. Each entry gets a fixed placeholder
embedding instead of a real one computed over its JSON text: paying for
a real embedding here would be wasted compute (and an unnecessary
runtime dependency on the embedding model) for data that is never
semantically searched, only fetched by exact key.
"""

import json
from typing import TypeVar

from memory.chroma_client import get as chroma_get
from memory.chroma_client import get_or_create_collection, upsert
from config.settings import get_settings
from models.enums import NodeName
from models.reports import BaseAgentReport
from utils.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseAgentReport)

# See module docstring: this collection is exact-key-only, so every
# entry shares this placeholder rather than a real computed embedding.
_PLACEHOLDER_EMBEDDING = [0.0]


def _entry_id(session_id: str, node: NodeName) -> str:
    """Deterministic id so re-saving a node's report (a revision) overwrites, not duplicates."""
    return f"{session_id}:{node.value}"


class SharedMemoryStore:
    """Read/write structured agent conclusions, keyed by (session_id, node)."""

    def __init__(self) -> None:
        self._settings = get_settings()

    async def save_report(self, session_id: str, node: NodeName, report: BaseAgentReport) -> None:
        """
        Persist `report` for `node` in this session.

        Uses upsert (not add), so when Reflection routes back to a node
        and the agent produces a revised report, the entry key
        (session_id + node) is reused rather than accumulating stale
        prior attempts under separate ids.
        """
        collection = await get_or_create_collection(self._settings.chroma_shared_memory_collection)
        await upsert(
            collection,
            ids=[_entry_id(session_id, node)],
            documents=[report.model_dump_json()],
            metadatas=[
                {
                    "session_id": session_id,
                    "node": node.value,
                    "report_type": report.__class__.__name__,
                }
            ],
            embeddings=[_PLACEHOLDER_EMBEDDING],
        )
        logger.info(
            "shared_memory_saved",
            session_id=session_id,
            node=node.value,
            report_type=report.__class__.__name__,
        )

    async def get_report(self, session_id: str, node: NodeName, model_cls: type[T]) -> T | None:
        """
        Fetch and parse a previously saved report, or None if `node` hasn't
        produced one yet in this session.

        Caller supplies `model_cls` (e.g. ValidationReport) rather than this
        module inferring it from metadata - keeps this module decoupled
        from the concrete report schemas in models/reports.py, and makes
        the return type precise for the caller (an agent asking for its
        own prior attempt, or a downstream agent reading an upstream
        conclusion).
        """
        collection = await get_or_create_collection(self._settings.chroma_shared_memory_collection)
        result = await chroma_get(collection, ids=[_entry_id(session_id, node)])
        documents = result.get("documents") or []
        if not documents:
            return None
        return model_cls.model_validate_json(documents[0])

    async def get_all_reports_raw(self, session_id: str) -> list[dict]:
        """
        Return every saved report for this session as raw metadata + parsed
        JSON, for observability surfaces (e.g. the Agent Monitor page,
        Phase 7) that want to display what's in memory without needing to
        know each report's concrete Pydantic type up front.
        """
        collection = await get_or_create_collection(self._settings.chroma_shared_memory_collection)
        result = await chroma_get(collection, where={"session_id": session_id})
        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []
        return [
            {"metadata": meta, "data": json.loads(doc)}
            for doc, meta in zip(documents, metadatas)
        ]