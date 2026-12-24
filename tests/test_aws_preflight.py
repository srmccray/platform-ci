"""Blackbox, BDD, and Hypothesis tests for platform_ci.aws_preflight."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.aws_preflight import (
    REQUIRED_DEPLOY_ACTIONS,
    default_action_resources,
    detect_cdk_diff_replacements,
    evaluate_simulation_results,
    parse_account_from_role_arn,
    simulate_deploy_role,
)
from platform_ci.cli.main import main
from platform_ci.core import AwsPreflightConfig, Finding


class StubIamSimulator:
    """In-memory IamSimulatorClient recording calls and returning preset decisions."""

    def __init__(self, overrides: Mapping[str, str] | None = None) -> None:
        self.overrides = dict(overrides or {})
        self.calls: list[tuple[str, list[str], list[str]]] = []

    def simulate_principal_policy(
        self,
        *,
        PolicySourceArn: str,
        ActionNames: Sequence[str],
        ResourceArns: Sequence[str],
    ) -> Mapping[str, object]:
        self.calls.append((PolicySourceArn, list(ActionNames), list(ResourceArns)))
        return {
            "EvaluationResults": [
                {
                    "EvalActionName": action,
                    "EvalDecision": self.overrides.get(action, "allowed"),
                }
                for action in ActionNames
            ]
        }


@scenario(
    "features/aws_preflight.feature",
    "AWS preflight detects cdk diff replacements and simulates resource-scoped IAM",
)
def test_aws_preflight_bdd() -> None:
    """Execute BDD scenario for cdk diff replacement and IAM simulation."""


@bdd_given(
    "a cdk diff file and parameterized stack, SSM, Lambda, ECR, and S3 prefixes",
    target_fixture="ctx",
)
def given_diff_and_prefixes(tmp_path: Path) -> dict[str, object]:
    bad_diff = tmp_path / "bad.diff"
    bad_diff.write_text(
        "Stack CustomStack\n"
        "[~] AWS::Lambda::Version ApiVersion (requires replacement)\n"
        "[-] AWS::S3::Bucket LegacyBucket destroy\n"
        "[~] AWS::RDS::DBInstance Db (requires replacement)\n"
        "[~] AWS::SQS::Queue Q (destroy and recreate)\n",
        encoding="utf-8",
    )
    safe_diff = tmp_path / "safe.diff"
    safe_diff.write_text(
        "Stack CustomStack\n"
        "[+] AWS::Lambda::Version ApiVersion\n"
        "[~] AWS::Lambda::Version OldVersion (requires replacement)\n",
        encoding="utf-8",
    )
    cfg = AwsPreflightConfig(
        region="us-west-2",
        stack_prefix="CustomStack",
        ssm_prefix="/custom/prod",
        function_name="custom-api",
        ecr_repo_name="custom-repo",
        bucket_prefix="custombucket",
    )
    return {"bad_diff": bad_diff, "safe_diff": safe_diff, "cfg": cfg}


@when(
    "Ops runs `uv run platform-ci aws-preflight --check-diff-file <path> --fail-on-replacement` "
    "and `simulate_deploy_role()`"
)
def when_run_aws_preflight(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    bad_diff = ctx["bad_diff"]
    safe_diff = ctx["safe_diff"]
    cfg = ctx["cfg"]
    assert isinstance(bad_diff, Path) and isinstance(safe_diff, Path) and isinstance(cfg, AwsPreflightConfig)

    ctx["bad_rc"] = main(
        ["aws-preflight", "--check-diff-file", str(bad_diff), "--fail-on-replacement", "--json"]
    )
    ctx["bad_json"] = json.loads(capsys.readouterr().out)
    ctx["safe_rc"] = main(
        ["aws-preflight", "--check-diff-file", str(safe_diff), "--fail-on-replacement"]
    )
    capsys.readouterr()

    stub = StubIamSimulator()
    ctx["sim_ok"] = simulate_deploy_role(
        "arn:aws:iam::123456789012:role/deploy-role", cfg, iam_client=stub
    )
    ctx["stub"] = stub


@then(
    "destructive replacements exit 1, AWS::Lambda::Version is ignored, "
    "and every required action is simulated against its parameterized ARN"
)
def then_verify_aws_preflight(ctx: dict[str, object]) -> None:
    assert ctx["bad_rc"] == 1
    assert ctx["safe_rc"] == 0
    bad_json = ctx["bad_json"]
    assert isinstance(bad_json, dict)
    assert bad_json["passed"] is False
    findings = bad_json["diff_findings"]
    assert isinstance(findings, list) and len(findings) == 3
    assert [f["line"] for f in findings] == [3, 4, 5]

    sim_ok = ctx["sim_ok"]
    assert sim_ok.compliant is True  # type: ignore[attr-defined]
    assert sim_ok.evaluated_actions == REQUIRED_DEPLOY_ACTIONS  # type: ignore[attr-defined]
    stub = ctx["stub"]
    assert isinstance(stub, StubIamSimulator)
    all_arns = [arn for _, _, arns in stub.calls for arn in arns]
    assert "arn:aws:cloudformation:us-west-2:123456789012:stack/CustomStack/example" in all_arns
    assert "arn:aws:ssm:us-west-2:123456789012:parameter/custom/prod/DATABASE_URL" in all_arns
    assert "arn:aws:lambda:us-west-2:123456789012:function:custom-api" in all_arns
    assert "arn:aws:ecr:us-west-2:123456789012:repository/custom-repo" in all_arns
    assert "arn:aws:s3:::custombucket-example" in all_arns
    assert "arn:aws:s3:::custombucket-example/index.html" in all_arns


def test_lazy_boto3_not_imported_on_diff_check(tmp_path: Path) -> None:
    diff_file = tmp_path / "clean.diff"
    diff_file.write_text("Stack Api\n[~] AWS::Lambda::Function Api\n", encoding="utf-8")
    sys.modules.pop("boto3", None)
    assert main(["aws-preflight", "--check-diff-file", str(diff_file), "--fail-on-replacement"]) == 0
    assert "boto3" not in sys.modules


def test_denied_iam_simulation_and_report_formatting() -> None:
    cfg = AwsPreflightConfig()
    stub = StubIamSimulator(overrides={"s3:PutObject": "implicitDeny"})
    report = simulate_deploy_role("arn:aws:iam::999988887777:role/ci", cfg, iam_client=stub)
    assert report.compliant is False
    assert report.denied_actions == (("s3:PutObject", "implicitDeny"),)
    assert report.to_dict()["evaluated_count"] == len(REQUIRED_DEPLOY_ACTIONS)
    assert "\n  " in report.to_json()
    assert (
        report.format_text()
        == "FAIL: aws-iam-simulation role=arn:aws:iam::999988887777:role/ci "
        f"(evaluated={len(REQUIRED_DEPLOY_ACTIONS)}, denied=1)"
    )
    assert parse_account_from_role_arn("bad-arn") == "*"
    resources = default_action_resources("bad-arn", cfg)
    assert resources["ecr:GetAuthorizationToken"] == ("*",)
    assert resources["sts:AssumeRole"] == ("arn:aws:iam::*:role/cdk-hnb659fds-deploy-role-*-us-east-1",)
    assert detect_cdk_diff_replacements(
        "[-] AWS::Lambda::Version ApiVersion1 destroy\n"
        "│ ├─ [-] 939189546140.dkr.ecr.us-east-1.${AWS::URLSuffix}/repo:tag\n"
    ) == []
    assert detect_cdk_diff_replacements("[-] AWS::IAM::Role Old") == [
        Finding(check="cdk-diff-replacement", line=1, message="[-] AWS::IAM::Role Old")
    ]


@settings(max_examples=25)
@given(
    decision=st.sampled_from(["allowed", "implicitDeny", "explicitDeny"]),
    missing_first=st.booleans(),
)
def test_evaluate_simulation_results_invariants(decision: str, missing_first: bool) -> None:
    decisions = {action: decision for action in REQUIRED_DEPLOY_ACTIONS}
    if missing_first:
        decisions.pop(REQUIRED_DEPLOY_ACTIONS[0])
    rep = evaluate_simulation_results("arn:aws:iam::123456789012:role/r", decisions)
    expected_ok = (decision == "allowed") and not missing_first
    assert rep.compliant is expected_ok
    if expected_ok:
        assert rep.denied_actions == ()
    else:
        assert len(rep.denied_actions) >= 1
