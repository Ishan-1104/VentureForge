"""
Configuration management for VentureForge AI.

Centralizes environment variable loading and validation (Groq/Tavily
keys, ChromaDB persistence path, log level, retry/threshold
constants) so no other package reads os.environ directly.
"""
