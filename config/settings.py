"""
Centralized, typed configuration for VentureForge AI.

Why pydantic-settings instead of raw os.environ reads scattered across
the codebase: every value here is validated once, at startup, with a
clear error if something required is missing - instead of a KeyError
three layers deep inside an agent halfway through a run. Every other
package (memory/, tools/, agents/, workflow/) imports `get_settings()`
rather than touching environment variables directly.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Typed application settings, loaded from environment variables / .env.

    Field names are lowercase-with-underscores; pydantic-settings matches
    them to environment variables case-insensitively (e.g. `groq_api_key`
    reads `GROQ_API_KEY`). See .env.example for the full documented list.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- LLM provider ---
    groq_api_key: str = Field(..., description="Groq API key.")
    groq_model: str = Field(
        default="llama-3.3-70b-versatile",
        description="Model used by the five content-producing agents.",
    )
    groq_judge_model: str = Field(
        default="llama-3.3-70b-versatile",
        description="Model used by the Reflection judge call (Phase 6). Deliberately a "
        "separate setting from groq_model so the judge can be swapped independently.",
    )

    # --- Search tool ---
    tavily_api_key: str = Field(..., description="Tavily Search API key.")

    # --- Memory (ChromaDB) ---
    chroma_persist_dir: str = Field(default="./chroma_data")
    chroma_shared_memory_collection: str = Field(default="shared_memory")
    chroma_rag_collection: str = Field(default="rag_store")

    # --- Reliability ---
    max_retries: int = Field(
        default=3, ge=1, description="Retry attempts for external API calls (Groq/Tavily/Chroma)."
    )
    max_node_retries: int = Field(
        default=2,
        ge=0,
        description="Loop-breaker limit: max times Reflection may route back to the same node.",
    )
    request_timeout_seconds: float = Field(default=30.0, gt=0)

    # --- Reflection / routing ---
    confidence_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Weighted confidence below which Reflection routes back for revision.",
    )

    # --- Logging ---
    log_level: str = Field(default="INFO")


@lru_cache
def get_settings() -> Settings:
    """
    Return the process-wide Settings singleton.

    Cached so environment parsing/validation happens exactly once per
    process, and so every caller shares the same values - important for
    things like retry_counters thresholds staying consistent across the
    whole graph run.
    """
    return Settings()