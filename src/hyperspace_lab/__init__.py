"""Local-first cognitive AI research tools."""

from .client import (
    DEFAULT_MODEL,
    GenerationResult,
    OllamaClient,
    OllamaConnectionError,
    OllamaError,
)

__all__ = [
    "DEFAULT_MODEL",
    "GenerationResult",
    "OllamaClient",
    "OllamaConnectionError",
    "OllamaError",
]
