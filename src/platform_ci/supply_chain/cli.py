"""CLI subcommand registration for platform_ci.supply_chain."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from platform_ci.supply_chain.cooldown_audit import MIN_COOLDOWN_DAYS, build_audit_report
from platform_ci.supply_chain.node_and_policies import run_supply_chain_checks


def _run_supply_chain_cmd(args: argparse.Namespace) -> int:
    report = run_supply_chain_checks(Path(args.repo_root).resolve())
    if args.as_json:
        sys.stdout.write(report.to_json() + "\n")
    else:
        stream = sys.stdout if report.passed else sys.stderr
        stream.write(report.format_text() + "\n")
    return 0 if report.passed else 1


def _run_dependency_audit_cmd(args: argparse.Namespace) -> int:
    try:
        report = build_audit_report(
            repo_root=Path(args.repo_root).resolve(),
            cooldown_days=int(args.cooldown_days),
            allow_emergency_cve=bool(args.allow_emergency_cve),
            run_audits=bool(args.run_audits),
        )
    except ValueError as exc:
        if args.as_json:
            sys.stdout.write(json.dumps({"passed": False, "error": str(exc)}, indent=2) + "\n")
        else:
            sys.stderr.write(f"ERROR: {exc}\n")
        return 1

    if args.as_json:
        sys.stdout.write(json.dumps(report, indent=2) + "\n")
    else:
        sys.stdout.write(
            f"Dependency Audit Report (cooldown={report['cooldown_days']}d, "
            f"cutoff={report['cutoff_iso']})\n"
        )
        cmds = report["manual_refresh_commands"]
        if isinstance(cmds, dict):
            for label, cmd in cmds.items():
                sys.stdout.write(f"  - {label}: {cmd}\n")
        audits = report["audits"]
        if isinstance(audits, dict):
            for name, res in audits.items():
                status = "OK" if isinstance(res, dict) and res.get("ok") else "FAIL"
                sys.stdout.write(f"  [{status}] {name}\n")
    return 0 if report["passed"] else 1


def register_cli(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register supply-chain and dependency-audit subcommands on the platform-ci parser."""
    p_sc = subparsers.add_parser(
        "supply-chain",
        help="Verify 40-char Action SHAs, @sha256: containers, Node pins, zero-uvx, and zero-CDN.",
    )
    p_sc.add_argument("--repo-root", default=".")
    p_sc.add_argument("--json", dest="as_json", action="store_true")
    p_sc.set_defaults(handler=_run_supply_chain_cmd)

    p_da = subparsers.add_parser(
        "dependency-audit",
        help="Compute >=7d release-age cooldown cutoff and run read-only dependency audits.",
    )
    p_da.add_argument("--repo-root", default=".")
    p_da.add_argument("--cooldown-days", type=int, default=MIN_COOLDOWN_DAYS)
    p_da.add_argument("--allow-emergency-cve", action="store_true")
    p_da.add_argument("--run-audits", action="store_true")
    p_da.add_argument("--json", dest="as_json", action="store_true")
    p_da.set_defaults(handler=_run_dependency_audit_cmd)
