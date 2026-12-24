"""CLI registration for aws-preflight subcommand."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from platform_ci.aws_preflight.iam_and_diff import (
    SimulationReport,
    check_cdk_diff_present,
    detect_cdk_diff_replacements,
    simulate_deploy_role,
)
from platform_ci.core import AwsPreflightConfig, CheckReport, Finding, PlatformCiConfig


def _resolve_aws_config(args: argparse.Namespace) -> AwsPreflightConfig:
    root = Path(args.repo_root).resolve()
    base = PlatformCiConfig.from_pyproject(root).aws
    return AwsPreflightConfig(
        region=args.region or base.region,
        stack_prefix=args.stack_prefix or base.stack_prefix,
        ssm_prefix=args.ssm_prefix or base.ssm_prefix,
        function_name=args.function_name or base.function_name,
        ecr_repo_name=args.ecr_repo_name or base.ecr_repo_name,
        bucket_prefix=args.bucket_prefix or base.bucket_prefix,
        bucket_name=args.bucket_name or base.bucket_name,
        distribution_id=args.distribution_id or base.distribution_id,
    )


def _run_aws_preflight(args: argparse.Namespace) -> int:
    aws_cfg = _resolve_aws_config(args)
    findings: list[Finding] = []
    sim_report: SimulationReport | None = None

    if args.check_diff_file:
        diff_path = Path(args.check_diff_file)
        if not diff_path.is_file():
            sys.stderr.write(f"FAIL: cdk diff file not found: {diff_path}\n")
            return 1
        diff_text = diff_path.read_text(encoding="utf-8")
        findings.extend(check_cdk_diff_present(diff_text))
        findings.extend(detect_cdk_diff_replacements(diff_text))

    if args.role_arn:
        sim_report = simulate_deploy_role(args.role_arn, aws_cfg)
        for action, decision in sim_report.denied_actions:
            findings.append(
                Finding(
                    check="aws-iam-simulation",
                    message=f"{action} evaluated to '{decision}' for {args.role_arn}",
                )
            )

    gate_checks = {"cdk-diff-replacement", "cdk-diff-missing"}
    diff_failed = bool(args.fail_on_replacement and any(f.check in gate_checks for f in findings))
    iam_failed = sim_report is not None and not sim_report.compliant
    passed = not diff_failed and not iam_failed

    report = CheckReport(name="aws-preflight", findings=tuple(findings))
    if args.json:
        payload: dict[str, object] = {
            "passed": passed,
            "diff_findings": [f.to_dict() for f in findings if f.check == "cdk-diff-replacement"],
            "diff_errors": [f.to_dict() for f in findings if f.check == "cdk-diff-missing"],
            "iam_simulation": sim_report.to_dict() if sim_report is not None else None,
        }
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        stream = sys.stdout if passed else sys.stderr
        if sim_report is not None:
            stream.write(sim_report.format_text() + "\n")
        stream.write(report.format_text() + "\n")
    return 0 if passed else 1


def register_cli(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the aws-preflight subcommand."""
    cmd = subparsers.add_parser(
        "aws-preflight",
        help="Detect destructive cdk diff replacements and simulate deploy IAM permissions.",
    )
    cmd.add_argument("--repo-root", default=".", help="Repository root for pyproject defaults.")
    cmd.add_argument("--check-diff-file", default=None, help="Path to captured cdk diff output.")
    cmd.add_argument(
        "--fail-on-replacement",
        action="store_true",
        help="Exit 1 when destructive replacements/deletions are detected.",
    )
    cmd.add_argument("--role-arn", default=None, help="IAM deploy role ARN to simulate.")
    cmd.add_argument("--region", default=None, help="AWS region override.")
    cmd.add_argument("--stack-prefix", default=None, help="CloudFormation stack prefix override.")
    cmd.add_argument("--ssm-prefix", default=None, help="SSM parameter prefix override.")
    cmd.add_argument("--function-name", default=None, help="Lambda function name override.")
    cmd.add_argument("--ecr-repo-name", default=None, help="ECR repository name override.")
    cmd.add_argument("--bucket-prefix", default=None, help="S3 bucket prefix override.")
    cmd.add_argument("--bucket-name", default=None, help="Exact S3 bucket name override.")
    cmd.add_argument("--distribution-id", default=None, help="CloudFront distribution ID override.")
    cmd.add_argument("--json", action="store_true", help="Emit JSON output.")
    cmd.set_defaults(handler=_run_aws_preflight)
