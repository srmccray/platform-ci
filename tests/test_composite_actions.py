"""Blackbox, BDD, and Hypothesis tests for composite actions and dogfooded workflows."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main
from platform_ci.supply_chain import is_digest_pinned_image, is_sha_pinned_action


@scenario(
    "features/composite_actions.feature",
    "Composite actions and dogfooded workflows pass supply-chain and schema tests",
)
def test_composite_actions_bdd() -> None:
    """Execute BDD scenario for composite actions and dogfooded workflows."""


@bdd_given(
    "actions/setup-toolchain, actions/verify-lambda-container, actions/verify-cdk, and updated .github/workflows/",
    target_fixture="ctx",
)
def given_actions_and_workflows() -> dict[str, object]:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    return {"repo_root": repo_root}


@when("Ops runs `uv run platform-ci supply-chain` and YAML contract tests")
def when_run_supply_chain_and_contracts(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo_root = ctx["repo_root"]
    assert isinstance(repo_root, Path)
    ctx["rc"] = main(["supply-chain", "--repo-root", str(repo_root)])
    capsys.readouterr()

    ctx["setup_yml"] = (repo_root / "actions/setup-toolchain/action.yml").read_text(encoding="utf-8")
    ctx["lambda_yml"] = (repo_root / "actions/verify-lambda-container/action.yml").read_text(
        encoding="utf-8"
    )
    ctx["cdk_yml"] = (repo_root / "actions/verify-cdk/action.yml").read_text(encoding="utf-8")
    ctx["ci_yml"] = (repo_root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    ctx["pages_yml"] = (repo_root / ".github/workflows/deploy-pages.yml").read_text(
        encoding="utf-8"
    )


@then("all checks exit 0 with 100% 40-char Action SHAs and @sha256: digests")
def then_verify_actions_and_workflows(ctx: dict[str, object]) -> None:
    assert ctx["rc"] == 0
    setup_yml = str(ctx["setup_yml"])
    lambda_yml = str(ctx["lambda_yml"])
    cdk_yml = str(ctx["cdk_yml"])
    ci_yml = str(ctx["ci_yml"])
    pages_yml = str(ctx["pages_yml"])

    assert 'using: "composite"' in setup_yml and 'default: "0.9.26"' in setup_yml
    assert "inputs.sync == 'true'" in setup_yml
    assert "latest" not in setup_yml.lower()
    assert "--provenance=false" in lambda_yml
    assert "use-qemu == 'true'" in lambda_yml
    assert "--default-test-env" in lambda_yml
    assert "aquasec/trivy:0.58.2@sha256:" in lambda_yml
    assert "npm ci --ignore-scripts" in cdk_yml and "npx cdk synth --quiet" in cdk_yml

    assert "./actions/setup-toolchain" in ci_yml
    assert "uv run platform-ci invariants --all" in ci_yml
    assert "uv run platform-ci supply-chain" in ci_yml
    assert "uv run platform-ci specops-guard --check-graph" in ci_yml
    assert "uv run platform-ci specops-guard --verify-pr --base-ref origin/main" in ci_yml

    assert "./actions/setup-toolchain" in pages_yml
    assert "uv run platform-ci build-docs" in pages_yml
    assert "path: site/" in pages_yml


def test_standalone_action_lambda_smoke_matches_and_runs(tmp_path: Path) -> None:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    action_smoke = repo_root / "actions/verify-lambda-container/lambda_smoke.py"
    pkg_smoke = repo_root / "src/platform_ci/scaffold/lambda_smoke.py"
    assert action_smoke.read_text(encoding="utf-8") == pkg_smoke.read_text(encoding="utf-8")
    smoke_src = action_smoke.read_text(encoding="utf-8")
    assert "from platform_ci" not in smoke_src and "import platform_ci" not in smoke_src

    mod = tmp_path / "standalone_app.py"
    mod.write_text(
        "def handler(e, c):\n    return {'statusCode': 200, 'body': '{\"status\":\"ok\"}'}\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(action_smoke), "--handler-module", "standalone_app:handler"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "OK: lambda-smoke" in proc.stdout


@settings(max_examples=25)
@given(
    hex_char=st.sampled_from(list("0123456789abcdef")),
    bad_tag=st.sampled_from(["v4", "main", "latest", "1234"]),
)
def test_action_and_image_pin_validators(hex_char: str, bad_tag: str) -> None:
    sha = hex_char * 40
    digest = hex_char * 64
    assert is_sha_pinned_action(f"actions/checkout@{sha}") is True
    assert is_sha_pinned_action(f"actions/checkout@{bad_tag}") is False
    assert is_digest_pinned_image(f"aquasec/trivy:0.58.2@sha256:{digest}") is True
    assert is_digest_pinned_image(f"aquasec/trivy:{bad_tag}") is False
