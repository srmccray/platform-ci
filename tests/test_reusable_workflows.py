"""Blackbox, BDD, and Hypothesis contract tests for reusable GitHub workflows."""

from __future__ import annotations

import re
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main

_REUSABLE_NAMES = (
    "reusable-deploy-serverless.yml",
    "reusable-mutation.yml",
    "reusable-canary.yml",
    "reusable-deploy-pages.yml",
    "reusable-dependency-audit.yml",
)
_FORBIDDEN_SERVICE_STRINGS = ("movie-ranking", "identity-service", "stephenmccray.com")


@scenario(
    "features/reusable_workflows.feature",
    "Reusable workflows satisfy supply-chain pinning and workflow_call contracts",
)
def test_reusable_workflows_bdd() -> None:
    """Execute BDD scenario for reusable workflow contracts and pinning."""


@bdd_given("the five reusable-*.yml workflows under .github/workflows/", target_fixture="ctx")
def given_reusable_workflows() -> dict[str, object]:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    texts = {
        name: (repo_root / ".github" / "workflows" / name).read_text(encoding="utf-8")
        for name in _REUSABLE_NAMES
    }
    return {"repo_root": repo_root, "texts": texts}


@when("Ops runs `uv run platform-ci supply-chain` and YAML contract tests")
def when_verify_reusables(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo_root = ctx["repo_root"]
    assert isinstance(repo_root, Path)
    ctx["rc"] = main(["supply-chain", "--repo-root", str(repo_root)])
    capsys.readouterr()


@then("all workflows pass with zero hardcoded service names and 100% immutable pins")
def then_assert_reusable_contracts(ctx: dict[str, object]) -> None:
    assert ctx["rc"] == 0
    texts = ctx["texts"]
    assert isinstance(texts, dict)

    for name, text in texts.items():
        assert "workflow_call:" in text, f"{name} missing workflow_call trigger"
        assert "permissions:" in text, f"{name} missing explicit permissions"
        assert "\nconcurrency:" not in text, f"{name} must not declare top-level concurrency"
        assert "&& ${{" not in text, f"{name} must pass shell commands via env, not && ${{{{ ... }}}}"
        assert "run: ${{" not in text, f"{name} must pass run commands via env, not inline ${{{{ ... }}}}"
        assert len(text.splitlines()) < 340, f"{name} exceeds line budget"
        lowered = text.lower()
        for forbidden in _FORBIDDEN_SERVICE_STRINGS:
            assert forbidden not in lowered, f"{name} hardcodes '{forbidden}'"

    deploy = texts["reusable-deploy-serverless.yml"]
    for req_input in (
        "stack-name:",
        "ssm-prefix:",
        "aws-region:",
        "function-name:",
        "ecr-repo-name:",
        "bucket-output-key:",
        "url-output-key:",
        "static-dir:",
        "static-build-cmd:",
        "static-exclude-args:",
        "AWS_DEPLOY_ROLE_ARN:",
    ):
        assert req_input in deploy
    assert "DATABASE_URL_UNPOOLED" in deploy and "DATABASE_URL" in deploy
    assert "public,max-age=31536000,immutable" in deploy
    assert "needs_static_bootstrap" in deploy
    assert "prev_version" in deploy and "update-alias" in deploy
    assert "AWS_PREFLIGHT_ROLE_ARN" in deploy
    assert "ubuntu-24.04-arm" in deploy
    assert "aquasec/trivy:0.58.2@sha256:" in deploy

    assert "mutation-gate" in texts["reusable-mutation.yml"]
    assert "smoke-check" in texts["reusable-canary.yml"]
    assert "check-db-mode:" in texts["reusable-canary.yml"]
    assert "daily-hour" in texts["reusable-canary.yml"]
    assert "build-docs" in texts["reusable-deploy-pages.yml"]
    assert "dependency-audit" in texts["reusable-dependency-audit.yml"]


@settings(max_examples=25)
@given(
    bad_uses=st.sampled_from(["actions/checkout@v4", "actions/setup-node@main", "org/act@latest"])
)
def test_workflow_pin_regex_rejects_mutable_tags(bad_uses: str) -> None:
    sha_re = re.compile(r"^[^@]+@[0-9a-f]{40}$")
    assert sha_re.match(bad_uses) is None
    assert sha_re.match("actions/checkout@" + "a" * 40) is not None
