"""Command-line tools for explicit local memory management."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .memory import MemoryStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hyperspace-memory",
        description="Save, search, inspect, export, and delete local research memories.",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Optional SQLite database path (default: private user data directory).",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    save = commands.add_parser("save", help="Save a memory explicitly.")
    save.add_argument("content", help="Memory text.")
    save.add_argument("--tags", default="", help="Comma-separated tags.")

    listing = commands.add_parser("list", help="List recent memories.")
    listing.add_argument("--limit", type=int, default=20)
    listing.add_argument("--offset", type=int, default=0)

    search = commands.add_parser("search", help="Search memory text and tags.")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=20)

    explain = commands.add_parser("explain", help="Show ranked memory matches and lexical score components.")
    explain.add_argument("query")
    explain.add_argument("--limit", type=int, default=20)

    show = commands.add_parser("show", help="Inspect one memory by ID.")
    show.add_argument("memory_id", type=int)

    edit = commands.add_parser("edit", help="Edit one memory and preserve its previous version.")
    edit.add_argument("memory_id", type=int)
    edit.add_argument("content", help="Replacement memory text.")
    edit.add_argument("--tags", default="", help="Replacement comma-separated tags.")

    history = commands.add_parser("history", help="Show saved revisions for one memory.")
    history.add_argument("memory_id", type=int)
    history.add_argument("--limit", type=int, default=20)

    delete = commands.add_parser("delete", help="Delete one memory by ID.")
    delete.add_argument("memory_id", type=int)
    delete.add_argument("--yes", action="store_true", help="Skip interactive confirmation.")

    export = commands.add_parser("export", help="Export all memories as JSON.")
    export.add_argument(
        "--output",
        default="-",
        help="Output file path (new file only), or '-' for standard output.",
    )
    return parser


def _print_entries(entries: list[object]) -> None:
    for entry in entries:
        print(f"ID: {entry.id} | Created: {entry.created_at}")
        if entry.tags:
            print("Tags: " + ", ".join(entry.tags))
        print(entry.content)
        print("-" * 60)
    if not entries:
        print("No matching memories found.")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        store = MemoryStore(args.db)
        if args.command == "save":
            tags = [tag.strip() for tag in args.tags.split(",") if tag.strip()]
            entry = store.save(args.content, tags)
            print(f"Saved memory #{entry.id}")
            print(f"Database: {store.db_path}")
        elif args.command == "list":
            _print_entries(store.list_entries(args.limit, args.offset))
        elif args.command == "search":
            _print_entries(store.search(args.query, args.limit))
        elif args.command == "explain":
            results = store.search_diagnostics(args.query, args.limit)
            for result in results:
                memory = result["memory"]
                print(f"Memory #{memory['id']} · {result['relevance_score']} relevance points")
                print("Matched fields: " + ", ".join(result["matched_fields"]))
                print("Matched terms: " + ", ".join(result["matched_terms"]))
                print("Score components: " + json.dumps(result["score_components"], sort_keys=True))
                print(memory["content"])
                print("-" * 60)
            if not results:
                print("No matching memories found.")
            print("Scores are lexical heuristics, not semantic similarity or probabilities.")
        elif args.command == "show":
            entry = store.get(args.memory_id)
            if entry is None:
                print(f"Memory #{args.memory_id} not found.", file=sys.stderr)
                return 1
            print(json.dumps(entry.to_dict(), ensure_ascii=False, indent=2))
        elif args.command == "edit":
            current = store.get(args.memory_id)
            if current is None:
                print(f"Memory #{args.memory_id} not found.", file=sys.stderr)
                return 1
            tags = [tag.strip() for tag in args.tags.split(",") if tag.strip()]
            updated = store.update(args.memory_id, args.content, tags, expected_updated_at=current.updated_at)
            print(f"Updated memory #{updated.id}; previous version preserved.")
        elif args.command == "history":
            revisions = store.history(args.memory_id, args.limit)
            for revision in revisions:
                print(f"Revision #{revision['revision_id']} · {revision['updated_at']}")
                print("Tags: " + ", ".join(revision["tags"]))
                print(revision["content"])
                print("-" * 60)
            if not revisions:
                print("No previous revisions found.")
        elif args.command == "delete":
            entry = store.get(args.memory_id)
            if entry is None:
                print(f"Memory #{args.memory_id} not found.")
                return 1
            if not args.yes:
                print(f"Delete memory #{entry.id}: {entry.content[:160]!r}")
                answer = input("Confirm deletion [y/N]: ").strip().casefold()
                if answer not in {"y", "yes"}:
                    print("Deletion cancelled.")
                    return 0
            print("Deleted." if store.delete(args.memory_id) else "Memory was already absent.")
        elif args.command == "export":
            exported = store.export_json()
            if args.output == "-":
                sys.stdout.write(exported)
            else:
                target = Path(args.output).expanduser()
                target.parent.mkdir(parents=True, exist_ok=True)
                descriptor = os.open(
                    target,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                    0o600,
                )
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    handle.write(exported)
                print(f"Exported memories to {target}")
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
