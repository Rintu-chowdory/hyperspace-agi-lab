"""Local-first cognitive AI research tools."""

from .client import (
    DEFAULT_MODEL,
    GenerationResult,
    OllamaClient,
    OllamaConnectionError,
    OllamaError,
)
from .memory import MemoryEntry, MemoryStore

__all__ = [
    "DEFAULT_MODEL",
    "GenerationResult",
    "MemoryEntry",
    "MemoryStore",
    "OllamaClient",
    "OllamaConnectionError",
    "OllamaError",
]
