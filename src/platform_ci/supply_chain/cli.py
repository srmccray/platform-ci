"""CLI subcommand registration for platform_ci.supply_chain."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from platform_ci.supply_chain.node_and_policies import run_supply_chain_checks


def _run_supply_chain_cmd(args: argparse.Namespace) -> int:
    report = run_supply_chain_checks(Path(args.repo_root).resolve())
    if args.as_json:
        sys.stdout.write(report.to_json() + "\n")
    else:
        stream = sys.stdout if report.passed else sys.stderr
        stream.write(report.format_text() + "\n")
    return 0 if report.passed else 1


def register_cli(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register supply-chain subcommands on the platform-ci parser."""
    p_sc = subparsers.add_parser(
        "supply-chain",
        help="Verify 40-char Action SHAs, @sha256: containers, Node pins, zero-uvx, and zero-CDN.",
    )
    p_sc.add_argument("--repo-root", default=".")
    p_sc.add_argument("--json", dest="as_json", action="store_true")
    p_sc.set_defaults(handler=_run_supply_chain_cmd)
