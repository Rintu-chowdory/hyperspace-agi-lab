"""CLI for read-only local planning proposals."""
from __future__ import annotations

import argparse
import json
import sys

from .client import DEFAULT_MODEL, OllamaError
from .planner import Planner, PlanningError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hyperspace-plan",
        description="Create a read-only project plan with a local Ollama model.",
    )
    parser.add_argument("--goal", required=True, help="Goal to plan (maximum 4,000 characters).")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Local model name (default: {DEFAULT_MODEL}).")
    parser.add_argument("--max-tokens", type=int, default=192, help="Maximum generated tokens (1-512); keep small for CPU-only systems.")
    parser.add_argument("--temperature", type=float, default=0.0, help="Sampling temperature (0-2).")
    parser.add_argument("--timeout", type=float, default=120, help="Request timeout in seconds (1-120).")
    parser.add_argument("--memory-id", type=int, action="append", default=[], metavar="ID", help="Explicitly include a saved memory; may be repeated.")
    parser.add_argument("--json", action="store_true", help="Print the validated plan as JSON.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        from .client import OllamaClient
        planner = Planner(OllamaClient(timeout_seconds=args.timeout))
        plan = planner.create_plan(
            args.goal,
            model=args.model,
            max_tokens=args.max_tokens,
            temperature=args.temperature,
            memory_ids=args.memory_id,
        )
    except (OllamaError, PlanningError, ValueError) as exc:
        print(f"Planning error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2))
        return 0

    print(f"GOAL: {plan.goal}\n")
    print(f"SUMMARY: {plan.summary}\n")
    print("PROPOSED TASKS:")
    for index, task in enumerate(plan.tasks, 1):
        print(f"\n{index}. {task.title}\n   {task.description}\n   Success: {task.success_criteria}\n   Requirement IDs: {", ".join(task.requirement_ids) or "none"}")
    if plan.assumptions:
        print("\nASSUMPTIONS:")
        for item in plan.assumptions:
            print(f"- {item}")
    if plan.risks:
        print("\nRISKS:")
        for item in plan.risks:
            print(f"- {item}")
    print(f"\nModel: {plan.model}")
    print("Selected memories: " + (", ".join(f"#{item}" for item in plan.memory_ids) or "none"))
    print("Execution performed: no (proposal only)")
    if plan.inference_duration_ns is not None:
        print(f"Inference duration: {plan.inference_duration_ns / 1_000_000_000:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
