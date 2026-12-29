"""CLI for sequential local planner evaluation; live inference is opt-in."""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from .client import DEFAULT_MODEL, OllamaClient
from .evaluation import CASE_FILE, load_cases, run_evaluation
from .planner import Planner

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hyperspace-eval", description="Evaluate local planner cases sequentially.")
    parser.add_argument("--case", action="append", help="Run only this case ID; repeatable.")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-tokens", type=int, default=192)
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--memory-id", type=int, action="append", default=[])
    parser.add_argument("--cases-file", default=str(CASE_FILE))
    parser.add_argument("--output", help="Output JSON path (default: experiments/results with timestamp).")
    parser.add_argument("--list-cases", action="store_true", help="List cases without inference.")
    parser.add_argument("--run-live", action="store_true", help="Explicitly allow local Ollama inference.")
    return parser

def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cases = load_cases(args.cases_file)
        if args.list_cases:
            for case in cases:
                print(f"{case['id']}: {case['goal']}")
            return 0
        if not args.run_live:
            print("Refusing inference: add --run-live to explicitly start local model evaluation.", file=sys.stderr)
            return 2
        if not 1 <= args.max_tokens <= 512 or not 1 <= args.timeout <= 120:
            raise ValueError("max-tokens must be 1..512 and timeout must be 1..120 seconds.")
        if args.case:
            requested = set(args.case)
            cases = [case for case in cases if case["id"] in requested]
            missing = requested - {case["id"] for case in cases}
            if missing:
                raise ValueError("Unknown case ID(s): " + ", ".join(sorted(missing)))
        if not cases:
            raise ValueError("No evaluation cases selected.")
        planner = Planner(OllamaClient(timeout_seconds=args.timeout))
        report = run_evaluation(cases, planner, model=args.model,
                                max_tokens=args.max_tokens, timeout=args.timeout,
                                memory_ids=args.memory_id)
        output = Path(args.output) if args.output else Path("experiments/results") / (
            "evaluation_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".json")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report["summary"], indent=2))
        print(f"Saved local evaluation report: {output}")
        print("Human review required; no semantic score was assigned.")
        return 0 if report["summary"]["failed_cases"] == 0 else 1
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Evaluation error: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
