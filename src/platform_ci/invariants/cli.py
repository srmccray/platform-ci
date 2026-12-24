"""CLI subcommand registration for platform_ci.invariants."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from platform_ci.invariants.pmac_and_security import run_all_invariants


def _run_invariants_cmd(args: argparse.Namespace) -> int:
    selected: set[str] = set()
    flag_map = (
        ("file_limits", "file-limits"),
        ("ddd", "ddd"),
        ("dag", "dag"),
        ("ids", "ids"),
        ("registries", "registries"),
        ("links", "links"),
        ("css", "css"),
        ("secrets", "secrets"),
    )
    for attr, key in flag_map:
        if getattr(args, attr, False):
            selected.add(key)

    if getattr(args, "all", False) or not selected:
        chosen: frozenset[str] | None = None
    else:
        chosen = frozenset(selected)

    report = run_all_invariants(
        Path(args.repo_root).resolve(),
        selected=chosen,
        strict_warnings=bool(args.strict_warnings),
    )
    if args.as_json:
        sys.stdout.write(report.to_json() + "\n")
    else:
        stream = sys.stdout if report.passed else sys.stderr
        stream.write(report.format_text() + "\n")
    return 0 if report.passed else 1


def register_cli(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the `invariants` subcommand on the platform-ci parser."""
    parser = subparsers.add_parser(
        "invariants",
        help="Run SpecOps, DDD, bounded-context DAG, link, CSS, and secret invariants.",
    )
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--all", action="store_true", help="Run all invariant checks (default).")
    parser.add_argument("--file-limits", action="store_true")
    parser.add_argument("--ddd", action="store_true")
    parser.add_argument("--dag", action="store_true")
    parser.add_argument("--ids", action="store_true")
    parser.add_argument("--registries", action="store_true")
    parser.add_argument("--links", action="store_true")
    parser.add_argument("--css", action="store_true")
    parser.add_argument("--secrets", action="store_true")
    parser.add_argument("--strict-warnings", action="store_true")
    parser.add_argument("--json", dest="as_json", action="store_true")
    parser.set_defaults(handler=_run_invariants_cmd)
