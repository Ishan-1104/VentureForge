"""
Cross-cutting infrastructure for VentureForge AI.

Home of the base retry/backoff/timeout wrapper (built once in
Phase 2, reused by memory/, tools/, and the judge model in Phase 6),
structured logging setup, and other shared low-level helpers that
do not belong to any single domain package.
"""
