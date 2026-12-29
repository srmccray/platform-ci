"""CLI registration for specops-guard, mutation-gate, and branch-protection."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from platform_ci.core import CheckReport, Finding, PlatformCiConfig
from platform_ci.specops_guard.branch_protection import inspect_or_apply_branch_protection
from platform_ci.specops_guard.graph_and_gate import (
    check_specops_graph,
    collect_refined_task_ids,
    evaluate_active_task_gate,
    extract_specops_tasks,
)
from platform_ci.specops_guard.mutation_gate import (
    evaluate_mutation_gate,
    parse_mutmut_results_text,
)


def _git_lines(root: Path, args: list[str]) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [line for line in proc.stdout.splitlines() if line.strip()]


def _run_specops_guard(args: argparse.Namespace) -> int:
    root = Path(args.repo_root).resolve()
    findings: list[Finding] = []
    run_graph = bool(args.check_graph) or (not args.verify_commit_msg and not args.verify_pr)
    cfg = PlatformCiConfig.from_pyproject(root)
    if run_graph:
        findings.extend(
            check_specops_graph(
                root,
                require_prs_on_complete=cfg.specops_guard.require_prs_on_complete
                and not args.no_require_prs,
            )
        )
    if args.verify_commit_msg:
        msg_path = Path(args.verify_commit_msg)
        msg_text = msg_path.read_text(encoding="utf-8") if msg_path.is_file() else ""
        staged = _git_lines(root, ["diff", "--cached", "--name-only"])
        if staged:
            findings.extend(
                evaluate_active_task_gate(
                    root, changed_files=staged, commit_messages=[msg_text], include_head=True
                )
            )
        else:
            task_ids = extract_specops_tasks([msg_text])
            active = collect_refined_task_ids(root, include_head=True)
            invalid = [tid for tid in task_ids if tid not in active]
            if not task_ids:
                findings.append(
                    Finding(
                        check="commit-msg-gate",
                        path=str(msg_path),
                        message="Commit message is missing 'SpecOps-Task: TASK-XXXX' trailer.",
                    )
                )
            elif invalid:
                findings.append(
                    Finding(
                        check="commit-msg-gate",
                        path=str(msg_path),
                        message=f"SpecOps-Task trailer(s) {invalid} are not active Refined tasks.",
                    )
                )
    if args.verify_pr:
        changed = _git_lines(root, ["diff", "--name-only", f"{args.base_ref}...HEAD"])
        raw_msgs = subprocess.run(
            ["git", "-C", str(root), "log", "--format=%B%x00", f"{args.base_ref}..HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        msgs = [m for m in raw_msgs.stdout.split("\x00") if m.strip()]
        owners = tuple(args.first_party_owner) or cfg.specops_guard.first_party_owners
        diff_text = ""
        if owners:
            diff_proc = subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "diff",
                    "--unified=0",
                    "--no-color",
                    "--no-ext-diff",
                    f"{args.base_ref}...HEAD",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            diff_text = diff_proc.stdout if diff_proc.returncode == 0 else ""
        findings.extend(
            evaluate_active_task_gate(
                root,
                changed_files=changed,
                commit_messages=msgs,
                diff_text=diff_text,
                first_party_owners=owners,
            )
        )

    report = CheckReport(name="specops-guard", findings=tuple(findings))
    output = report.to_json() if args.json else report.format_text()
    stream = sys.stdout if (args.json or report.passed) else sys.stderr
    stream.write(output + "\n")
    return 0 if report.passed else 1


def _run_mutation_gate(args: argparse.Namespace) -> int:
    if args.results_file:
        text = Path(args.results_file).read_text(encoding="utf-8")
    else:
        proc = subprocess.run(
            ["uv", "run", "mutmut", "results", "--all", "true"],
            capture_output=True,
            text=True,
            check=False,
        )
        text = proc.stdout
    counts = parse_mutmut_results_text(text)
    report = evaluate_mutation_gate(
        killed=counts["killed"],
        timeout=counts["timeout"],
        survived=counts["survived"],
        suspicious=counts["suspicious"],
        min_score=args.min_score,
        require_mutants=args.require_mutants,
    )
    output = report.to_json() if args.json else report.format_text()
    stream = sys.stdout if (args.json or report.passed) else sys.stderr
    stream.write(output + "\n")
    return 0 if report.passed else 1


def _run_branch_protection(args: argparse.Namespace) -> int:
    root = Path(args.repo_root).resolve()
    cfg = PlatformCiConfig.from_pyproject(root).branch_protection
    repo = args.repo or cfg.repo
    branch = args.branch or cfg.branch
    checks = tuple(args.required_check) if args.required_check else cfg.required_checks
    if not repo:
        sys.stderr.write(
            "FAIL: branch-protection requires --repo or [tool.platform_ci.branch_protection].repo\n"
        )
        return 1
    try:
        report = inspect_or_apply_branch_protection(
            repo=repo,
            branch=branch,
            required_checks=checks,
            apply=bool(args.apply),
        )
    except RuntimeError as exc:
        sys.stderr.write(f"FAIL: {exc}\n")
        return 1
    output = report.to_json() if args.json else report.format_text()
    stream = sys.stdout if (args.json or report.compliant) else sys.stderr
    stream.write(output + "\n")
    return 0 if report.compliant else 1


def register_cli(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register specops-guard, mutation-gate, and branch-protection subcommands."""
    guard = subparsers.add_parser("specops-guard", help="Verify SpecOps PMaC graph and task gates.")
    guard.add_argument("--repo-root", default=".", help="Repository root path.")
    guard.add_argument(
        "--check-graph", action="store_true", help="Verify PMaC bidirectional graph."
    )
    guard.add_argument(
        "--no-require-prs", action="store_true", help="Allow complete tasks without prs."
    )
    guard.add_argument("--verify-commit-msg", default=None, help="Verify commit message file.")
    guard.add_argument("--verify-pr", action="store_true", help="Verify PR diff & commit trailers.")
    guard.add_argument("--base-ref", default="origin/main", help="Base ref for --verify-pr.")
    guard.add_argument(
        "--first-party-owner",
        action="append",
        default=[],
        help="Owner whose SHA-pin-only PRs pass --verify-pr without a trailer (repeatable; "
        "overrides [tool.platform_ci.specops_guard].first_party_owners).",
    )
    guard.add_argument("--json", action="store_true", help="Emit JSON output.")
    guard.set_defaults(handler=_run_specops_guard)

    mut = subparsers.add_parser("mutation-gate", help="Enforce mutmut kill score threshold.")
    mut.add_argument("--results-file", default=None, help="Path to mutmut results text file.")
    mut.add_argument("--min-score", type=float, default=80.0, help="Minimum kill percentage.")
    mut.add_argument("--require-mutants", action="store_true", help="Fail if 0 mutants scored.")
    mut.add_argument("--json", action="store_true", help="Emit JSON output.")
    mut.set_defaults(handler=_run_mutation_gate)

    bp = subparsers.add_parser(
        "branch-protection", help="Verify or apply GitHub branch protection."
    )
    bp.add_argument("--repo-root", default=".", help="Repository root path.")
    bp.add_argument("--repo", default=None, help="GitHub repository (owner/repo).")
    bp.add_argument("--branch", default=None, help="Target branch name.")
    bp.add_argument("--required-check", action="append", default=[], help="Required status check.")
    bp.add_argument("--check", action="store_true", help="Verify branch protection rules.")
    bp.add_argument(
        "--apply", action="store_true", help="Apply branch protection rules via gh api."
    )
    bp.add_argument("--json", action="store_true", help="Emit JSON output.")
    bp.set_defaults(handler=_run_branch_protection)
