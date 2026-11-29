"""Read-only command line entry point."""

import argparse
import json

from .adapter import ProviderUsageAdapter


def main() -> int:
    parser = argparse.ArgumentParser(description="Read sanitized Codex provider usage through the app-server stdio protocol.")
    parser.add_argument("--codex", help="Codex executable; defaults to PATH")
    parser.add_argument("--timeout", type=float, default=8.0, help="Seconds per attempt (0.2–30; default 8)")
    parser.add_argument("--attempts", type=int, default=2, help="Maximum attempts (1–3; default 2)")
    args = parser.parse_args()
    try:
        result = ProviderUsageAdapter(args.codex, timeout_seconds=args.timeout, max_attempts=args.attempts).read()
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["observation"]["stale"] is False else 2
