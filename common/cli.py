"""Command-line options shared by every tool's run.py."""
from __future__ import annotations

import argparse


def base_parser(tool: str, description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=f"python bench.py {tool}",
        description=description,
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--targets", default="1,2,3,4,5",
                   help="Comma-separated target ids: 1 static, 2 SPA, 3 Decathlon UK, 4 Bayut, 5 session")
    p.add_argument("--runs", type=int, default=3,
                   help="Runs per target. Use --targets 3 --runs 20 for the Decathlon rerun")
    p.add_argument("--delay", type=float, default=2.0, help="Seconds to wait between requests")
    p.add_argument("--timeout", type=float, default=60.0, help="Per-request timeout in seconds")
    p.add_argument("--session-minutes", type=int, default=10, help="Length of the target 5 session test")
    p.add_argument("--session-interval", type=int, default=60, help="Seconds between session checks")
    p.add_argument("--label", default="", help="Suffix for the results folder, e.g. premium-tier")
    p.add_argument("--no-raw", action="store_true", help="Do not save page snapshots")
    return p


def parse_targets(value: str) -> list[int]:
    ids = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        n = int(part)
        if n not in (1, 2, 3, 4, 5):
            raise SystemExit(f"Unknown target {n}; use 1-5")
        ids.append(n)
    return ids
