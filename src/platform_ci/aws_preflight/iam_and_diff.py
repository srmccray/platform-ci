"""CDK diff replacement detector and resource-scoped IAM policy simulator."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from platform_ci.core import AwsPreflightConfig, Finding

REQUIRED_DEPLOY_ACTIONS: tuple[str, ...] = (
    "cloudformation:DescribeStacks",
    "ssm:GetParameter",
    "ssm:GetParametersByPath",
    "lambda:UpdateFunctionCode",
    "lambda:GetFunction",
    "lambda:GetFunctionConfiguration",
    "lambda:PublishVersion",
    "lambda:UpdateAlias",
    "lambda:CreateAlias",
    "lambda:GetAlias",
    "cloudfront:CreateInvalidation",
    "ecr:GetAuthorizationToken",
    "ecr:BatchCheckLayerAvailability",
    "ecr:CompleteLayerUpload",
    "ecr:InitiateLayerUpload",
    "ecr:PutImage",
    "ecr:UploadLayerPart",
    "ecr:BatchGetImage",
    "ecr:GetDownloadUrlForLayer",
    "ecr:GetRepositoryPolicy",
    "ecr:SetRepositoryPolicy",
    "s3:ListBucket",
    "s3:GetObject",
    "s3:PutObject",
    "s3:DeleteObject",
    "sts:AssumeRole",
)

_DESTROY_LINE_RE = re.compile(r"^\s*\[-\]\s+AWS::\S+")
_ROLE_ACCOUNT_RE = re.compile(r"^arn:aws:iam::(\d{12}):role/")


class IamSimulatorClient(Protocol):
    """Protocol matching boto3 IAM client's simulate_principal_policy method."""

    def simulate_principal_policy(
        self,
        *,
        PolicySourceArn: str,
        ActionNames: Sequence[str],
        ResourceArns: Sequence[str],
    ) -> Mapping[str, object]:
        """Simulate IAM policy evaluation for actions against target resources."""


@dataclass(frozen=True)
class SimulationReport:
    """Structured outcome of simulating required deploy IAM actions."""

    role_arn: str
    evaluated_actions: tuple[str, ...]
    denied_actions: tuple[tuple[str, str], ...]
    compliant: bool

    def to_dict(self) -> dict[str, object]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "role_arn": self.role_arn,
            "evaluated_count": len(self.evaluated_actions),
            "denied_actions": [
                {"action": action, "decision": decision}
                for action, decision in self.denied_actions
            ],
            "compliant": self.compliant,
        }

    def to_json(self) -> str:
        """Serialize report to pretty-printed JSON."""
        return json.dumps(self.to_dict(), indent=2)

    def format_text(self) -> str:
        """Render a concise plain-text summary."""
        status = "OK" if self.compliant else "FAIL"
        return (
            f"{status}: aws-iam-simulation role={self.role_arn} "
            f"(evaluated={len(self.evaluated_actions)}, denied={len(self.denied_actions)})"
        )


def detect_cdk_diff_replacements(diff_text: str) -> list[Finding]:
    """Detect destructive resource replacements/deletions in cdk diff output."""
    findings: list[Finding] = []
    for lineno, raw_line in enumerate(diff_text.splitlines(), start=1):
        if "AWS::Lambda::Version" in raw_line:
            continue
        lowered = raw_line.lower()
        if (
            "requires replacement" in lowered
            or "destroy and recreate" in lowered
            or _DESTROY_LINE_RE.match(raw_line)
        ):
            findings.append(
                Finding(
                    check="cdk-diff-replacement",
                    line=lineno,
                    message=raw_line.strip(),
                )
            )
    return findings


def check_cdk_diff_present(diff_text: str) -> list[Finding]:
    """Return an error unless diff_text contains a ``Stack <name>`` section.

    cdk prints that header for every diffed stack, even with no differences, so a
    file without one means cdk diff never ran (wrong working directory, missing
    credentials, synth error) and the replacement scan would pass vacuously.
    """
    if any(line.startswith("Stack ") for line in diff_text.splitlines()):
        return []
    return [
        Finding(
            check="cdk-diff-missing",
            message=(
                "cdk diff output contains no 'Stack <name>' section; cdk diff did not run, "
                "so replacements cannot be checked"
            ),
        )
    ]


def parse_account_from_role_arn(role_arn: str) -> str:
    """Extract the 12-digit AWS account ID from an IAM role ARN, or '*' if absent."""
    match = _ROLE_ACCOUNT_RE.match(role_arn.strip())
    return match.group(1) if match else "*"


def default_action_resources(
    role_arn: str,
    config: AwsPreflightConfig,
) -> dict[str, tuple[str, ...]]:
    """Map every required deploy action to its parameterized target resource ARN(s)."""
    account = parse_account_from_role_arn(role_arn)
    ssm_prefix = config.ssm_prefix.lstrip("/")
    fn_arn = f"arn:aws:lambda:{config.region}:{account}:function:{config.function_name}"
    ecr_arn = f"arn:aws:ecr:{config.region}:{account}:repository/{config.ecr_repo_name}"
    bucket = config.bucket_name.strip() or f"{config.bucket_prefix}-example"
    dist_id = config.distribution_id.strip() or "EEXAMPLE"

    mapping: dict[str, tuple[str, ...]] = {}
    for action in REQUIRED_DEPLOY_ACTIONS:
        if action == "cloudformation:DescribeStacks":
            mapping[action] = (
                f"arn:aws:cloudformation:{config.region}:{account}:stack/{config.stack_prefix}/example",
            )
        elif action.startswith("ssm:"):
            mapping[action] = (
                f"arn:aws:ssm:{config.region}:{account}:parameter/{ssm_prefix}/DATABASE_URL",
            )
        elif action.startswith("lambda:"):
            mapping[action] = (fn_arn,)
        elif action == "cloudfront:CreateInvalidation":
            mapping[action] = (f"arn:aws:cloudfront::{account}:distribution/{dist_id}",)
        elif action == "ecr:GetAuthorizationToken":
            mapping[action] = ("*",)
        elif action.startswith("ecr:"):
            mapping[action] = (ecr_arn,)
        elif action == "s3:ListBucket":
            mapping[action] = (f"arn:aws:s3:::{bucket}",)
        elif action.startswith("s3:"):
            mapping[action] = (f"arn:aws:s3:::{bucket}/index.html",)
        elif action == "sts:AssumeRole":
            mapping[action] = (
                f"arn:aws:iam::{account}:role/cdk-hnb659fds-deploy-role-{account}-{config.region}",
            )
    return mapping


def evaluate_simulation_results(
    role_arn: str,
    decisions: Mapping[str, str],
    required_actions: Sequence[str] = REQUIRED_DEPLOY_ACTIONS,
) -> SimulationReport:
    """Evaluate action -> EvalDecision results against required deploy actions."""
    denied: list[tuple[str, str]] = []
    evaluated: list[str] = []
    for action in required_actions:
        evaluated.append(action)
        decision = str(decisions.get(action, "missing")).strip()
        if decision != "allowed":
            denied.append((action, decision))
    return SimulationReport(
        role_arn=role_arn,
        evaluated_actions=tuple(evaluated),
        denied_actions=tuple(denied),
        compliant=len(denied) == 0,
    )


def simulate_deploy_role(
    role_arn: str,
    config: AwsPreflightConfig,
    *,
    iam_client: IamSimulatorClient | None = None,
) -> SimulationReport:
    """Simulate resource-scoped IAM permissions for role_arn, lazy-importing boto3 if needed."""
    client = iam_client
    if client is None:
        import boto3

        client = boto3.client("iam", region_name=config.region)

    action_resources = default_action_resources(role_arn, config)
    grouped: dict[tuple[str, ...], list[str]] = {}
    for action, arns in action_resources.items():
        grouped.setdefault(arns, []).append(action)

    decisions: dict[str, str] = {}
    for arns, actions in grouped.items():
        response = client.simulate_principal_policy(
            PolicySourceArn=role_arn,
            ActionNames=actions,
            ResourceArns=list(arns),
        )
        raw_results = response.get("EvaluationResults", [])
        if isinstance(raw_results, list):
            for entry in raw_results:
                if isinstance(entry, Mapping):
                    name = str(entry.get("EvalActionName", "")).strip()
                    decision = str(entry.get("EvalDecision", "missing")).strip()
                    if name:
                        decisions[name] = decision

    return evaluate_simulation_results(role_arn, decisions)
