"""Command-line entry point for bounded local inference."""
from __future__ import annotations

import argparse
import sys

from .client import DEFAULT_MODEL, OllamaClient, OllamaError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hyperspace-lab",
        description="Run one bounded prompt against a local Ollama model.",
    )
    parser.add_argument("--prompt", required=True, help="Prompt text (maximum 12,000 characters).")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Local model name (default: {DEFAULT_MODEL}).")
    parser.add_argument("--max-tokens", type=int, default=128, help="Maximum generated tokens (1-512).")
    parser.add_argument("--temperature", type=float, default=0.2, help="Sampling temperature (0-2).")
    parser.add_argument("--timeout", type=float, default=45, help="Request timeout in seconds (1-120).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        client = OllamaClient(timeout_seconds=args.timeout)
        result = client.generate(
            prompt=args.prompt,
            model=args.model,
            max_tokens=args.max_tokens,
            temperature=args.temperature,
        )
    except (OllamaError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(f"Model: {result.model}")
    print(result.response)
    if result.total_duration_ns is not None:
        print(f"\nInference duration: {result.total_duration_ns / 1_000_000_000:.2f}s")
    return 0
