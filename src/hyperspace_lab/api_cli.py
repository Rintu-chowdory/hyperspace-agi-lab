"""Command-line entry point for the loopback-only HTTP API."""
from __future__ import annotations

import argparse

from .api import serve


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Hyperspace AGI Lab API.")
    parser.add_argument("--host", default="127.0.0.1", help="Loopback address only (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8766, help="TCP port (1024-65535).")
    args = parser.parse_args()
    try:
        serve(args.host, args.port)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
