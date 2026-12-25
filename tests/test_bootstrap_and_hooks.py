"""Blackbox, BDD, and Hypothesis tests for scaffold.bootstrap and scaffold.hooks."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main
from platform_ci.scaffold import (
    HOOK_TEMPLATES,
    bootstrap_repository,
    install_git_hooks,
    resolve_git_hooks_dir,
    validate_ci_sha,
)

_TEST_SHA = "a" * 40


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


@scenario(
    "features/bootstrap_and_hooks.feature",
    "Bootstrap and worktree-safe hooks installer generate and verify compliant files",
)
def test_bootstrap_and_hooks_bdd() -> None:
    """Execute BDD scenario for polyrepo bootstrap and worktree-safe hooks."""


@bdd_given("a target repository or git worktree and a 40-char platform-ci SHA", target_fixture="ctx")
def given_git_repo_and_worktree(tmp_path: Path) -> dict[str, object]:
    repo = tmp_path / "svc"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    (repo / "README.md").write_text("# svc\n", encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "keep.py").write_text("X = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")

    wt = tmp_path / "wt-1"
    _git(repo, "worktree", "add", str(wt), "-b", "feat/TASK-0001")
    return {"repo": repo, "wt": wt, "sha": _TEST_SHA}


@when(
    "Dev runs `platform-ci bootstrap --dir <tmp> --ci-sha <40-sha>` "
    "and `platform-ci hooks install --repo <tmp> --check`"
)
def when_run_bootstrap_and_hooks(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo = ctx["repo"]
    wt = ctx["wt"]
    sha = str(ctx["sha"])
    assert isinstance(repo, Path) and isinstance(wt, Path)

    ctx["boot_rc"] = main(
        [
            "bootstrap",
            "--dir",
            str(repo),
            "--ci-sha",
            sha,
            "--service-name",
            "billing-api",
            "--stack-name",
            "BillingStack",
            "--json",
        ]
    )
    ctx["boot_json"] = json.loads(capsys.readouterr().out)
    ctx["boot_check_rc"] = main(
        [
            "bootstrap",
            "--dir",
            str(repo),
            "--ci-sha",
            sha,
            "--service-name",
            "billing-api",
            "--stack-name",
            "BillingStack",
            "--check",
        ]
    )
    capsys.readouterr()

    ctx["hooks_wt_install_rc"] = main(["hooks", "install", "--repo", str(wt), "--json"])
    ctx["hooks_wt_json"] = json.loads(capsys.readouterr().out)
    ctx["hooks_wt_check_rc"] = main(["hooks", "install", "--repo", str(wt), "--check"])
    capsys.readouterr()

    ctx["supply_rc"] = main(["supply-chain", "--repo-root", str(repo)])
    capsys.readouterr()


@then("all files are created cleanly, hooks pass --check in worktrees, and `platform-ci supply-chain` exits 0")
def then_verify_bootstrap_and_hooks(ctx: dict[str, object]) -> None:
    repo = ctx["repo"]
    assert isinstance(repo, Path)
    assert ctx["boot_rc"] == 0
    assert ctx["boot_check_rc"] == 0
    assert ctx["hooks_wt_install_rc"] == 0
    assert ctx["hooks_wt_check_rc"] == 0
    assert ctx["supply_rc"] == 0

    boot_json = ctx["boot_json"]
    assert boot_json == {
        "target_dir": str(repo.resolve()),
        "ci_sha": _TEST_SHA,
        "dry_run": False,
        "check_only": False,
        "written": [
            ".github/dependabot.yml",
            ".github/workflows/ci.yml",
            ".github/workflows/deploy.yml",
            ".github/workflows/mutation.yml",
            ".github/workflows/canary.yml",
            ".github/workflows/deploy-pages.yml",
            ".github/workflows/dependency-audit.yml",
            "Dockerfile",
            "AGENTS.md",
        ],
        "drifted": [],
        "compliant": True,
    }

    hooks_json = ctx["hooks_wt_json"]
    assert isinstance(hooks_json, dict)
    assert hooks_json["compliant"] is True
    assert hooks_json["installed"] == ["pre-commit", "commit-msg", "pre-push"]
    assert hooks_json["drifted"] == []
    assert "hooks" in str(hooks_json["hooks_dir"])

    for small in ("mutation.yml", "canary.yml", "deploy-pages.yml", "dependency-audit.yml"):
        lines = (repo / ".github" / "workflows" / small).read_text(encoding="utf-8").splitlines()
        assert len(lines) <= 35
    deploy_text = (repo / ".github/workflows/deploy.yml").read_text(encoding="utf-8")
    assert len(deploy_text.splitlines()) <= 55
    assert f"reusable-deploy-serverless.yml@{_TEST_SHA}" in deploy_text
    assert "stack-name: BillingStack" in deploy_text
    assert "ssm-prefix: billing-api/prod" in deploy_text
    assert "function-name: billing-api" in deploy_text
    assert "ecr-repo-name: billing-api" in deploy_text
    assert (repo / ".github/dependabot.yml").read_text(encoding="utf-8") == (
        "version: 2\n"
        "updates:\n"
        "  - package-ecosystem: github-actions\n"
        '    directory: "/"\n'
        "    schedule:\n      interval: monthly\n"
        "    open-pull-requests-limit: 0\n"
        "  - package-ecosystem: pip\n"
        '    directory: "/"\n'
        "    schedule:\n      interval: monthly\n"
        "    open-pull-requests-limit: 0\n"
        "  - package-ecosystem: npm\n"
        '    directory: "/infra"\n'
        "    schedule:\n      interval: monthly\n"
        "    open-pull-requests-limit: 0\n"
        "  - package-ecosystem: docker\n"
        '    directory: "/"\n'
        "    schedule:\n      interval: monthly\n"
        "    open-pull-requests-limit: 0\n"
    )
    assert (repo / ".github/workflows/ci.yml").read_text(encoding="utf-8") == (
        "name: CI (billing-api)\n\n"
        "on:\n  push:\n    branches: [main]\n  pull_request:\n    branches: [main]\n\n"
        "permissions:\n  contents: read\n  pull-requests: read\n\n"
        "jobs:\n  ci:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
        "        with:\n          fetch-depth: 0\n"
        "      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951\n"
        '        with:\n          version: "0.9.26"\n          enable-cache: true\n'
        "      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0\n"
        '        with:\n          python-version: "3.13"\n'
        "      - run: uv sync --locked\n"
        "      - run: uv run platform-ci invariants --all\n"
        "      - run: uv run platform-ci supply-chain\n"
        "      - run: uv run platform-ci specops-guard --check-graph\n"
        "      - run: uv run pytest\n"
    )
    assert (repo / "Dockerfile").read_text(encoding="utf-8") == (
        "FROM ghcr.io/astral-sh/uv:0.9.26@sha256:9a23023be68b2ed09750ae636228e903a54a05ea56ed03a934d00fe9fbeded4b AS uv\n"
        "FROM public.ecr.aws/lambda/python:3.13@sha256:52dd585ea7dcaf2f13d7fc3c8413472c9afac1747dd56177e37bdaa94852c23a\n"
        "COPY --from=uv /uv /bin/uv\n"
        "WORKDIR ${LAMBDA_TASK_ROOT}\n"
        "COPY pyproject.toml uv.lock ./\n"
        "RUN uv export --frozen --no-dev --no-editable -o /tmp/requirements.txt \\\n"
        "    && pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \\\n"
        "    && rm -f /tmp/requirements.txt\n"
        "COPY src/ ./src/\n"
        'CMD ["app.main.handler"]\n'
    )
    assert (repo / "src" / "keep.py").read_text(encoding="utf-8") == "X = 1\n"
    assert not (repo / "scripts" / "hooks").exists()
    assert (repo / ".github/workflows/mutation.yml").read_text(encoding="utf-8") == (
        "name: Mutation Gate (billing-api)\n\n"
        "on:\n  schedule:\n    - cron: '0 6 * * 1'\n  workflow_dispatch:\n\n"
        "permissions:\n  contents: read\n\n"
        "jobs:\n  mutation:\n"
        f"    uses: srmccray/platform-ci/.github/workflows/reusable-mutation.yml@{_TEST_SHA}\n"
        '    with:\n      min-score: "80"\n'
    )
    assert (repo / ".github/workflows/canary.yml").read_text(encoding="utf-8") == (
        "name: Canary (billing-api)\n\n"
        "on:\n  schedule:\n    - cron: '17 * * * *'\n  workflow_dispatch:\n\n"
        "permissions:\n  contents: read\n\n"
        "jobs:\n  canary:\n"
        f"    uses: srmccray/platform-ci/.github/workflows/reusable-canary.yml@{_TEST_SHA}\n"
        "    with:\n      base-url: ${{ vars.SERVICE_URL }}\n"
    )
    assert (repo / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8") == (
        "name: Deploy Pages (billing-api)\n\n"
        "on:\n  workflow_dispatch:\n\n"
        "permissions:\n  contents: read\n  pages: write\n  id-token: write\n\n"
        "jobs:\n  pages:\n"
        f"    uses: srmccray/platform-ci/.github/workflows/reusable-deploy-pages.yml@{_TEST_SHA}\n"
        "    with:\n      site-title: billing-api\n"
    )
    assert (repo / ".github/workflows/dependency-audit.yml").read_text(encoding="utf-8") == (
        "name: Dependency Audit (billing-api)\n\n"
        "on:\n  schedule:\n    - cron: '0 8 1 * *'\n  workflow_dispatch:\n\n"
        "permissions:\n  contents: read\n\n"
        "jobs:\n  audit:\n"
        f"    uses: srmccray/platform-ci/.github/workflows/reusable-dependency-audit.yml@{_TEST_SHA}\n"
        '    with:\n      cooldown-days: "7"\n'
    )


def test_bootstrap_dry_run_drift_and_agents_preserve(tmp_path: Path, capsys: CaptureFixture[str]) -> None:
    (tmp_path / "AGENTS.md").write_text("# Custom\n\nExisting rules.\n", encoding="utf-8")
    dry = bootstrap_repository(tmp_path, ci_sha=_TEST_SHA, dry_run=True)
    assert dry.compliant is True and "AGENTS.md" in dry.written
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# Custom\n\nExisting rules.\n"

    rep = bootstrap_repository(tmp_path, ci_sha=_TEST_SHA)
    assert rep.compliant is True and "\n  " in rep.to_json()
    assert "OK: bootstrap dir=" in rep.format_text()
    agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "Existing rules.\n\n<!-- BEGIN CUSTOM INVARIANTS -->" in agents
    assert "<!-- END CUSTOM INVARIANTS -->" in agents

    # Merge into existing custom invariants block without overwriting consumer rules,
    # while upgrading legacy bare ADR-0013..0015 lines in place.
    (tmp_path / "AGENTS.md").write_text(
        "# Custom\n\n<!-- BEGIN CUSTOM INVARIANTS -->\n"
        "4. **Zero-Runtime-Bloat Stdlib CI (`ADR-0013`)**: Keep `platform-ci` strictly in dev dependencies.\n"
        "7. **Consumer Rule**: Keep this.\n"
        "<!-- END CUSTOM INVARIANTS -->\n",
        encoding="utf-8",
    )
    updated = bootstrap_repository(tmp_path, ci_sha=_TEST_SHA)
    assert "AGENTS.md" in updated.written
    merged_agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "7. **Consumer Rule**: Keep this." in merged_agents
    assert "platform-ci ADR-0013" in merged_agents
    assert "(`ADR-0013`)" not in merged_agents

    # Drift detection without --force leaves file intact and reports drifted
    (tmp_path / ".github/dependabot.yml").write_text("version: 2\n", encoding="utf-8")
    drifted = bootstrap_repository(tmp_path, ci_sha=_TEST_SHA)
    assert drifted.compliant is False and drifted.drifted == (".github/dependabot.yml",)
    assert "FAIL: bootstrap dir=" in drifted.format_text()

    forced = bootstrap_repository(tmp_path, ci_sha=_TEST_SHA, force=True)
    assert forced.compliant is True and forced.written == (".github/dependabot.yml",)
    assert bootstrap_repository(tmp_path, ci_sha=_TEST_SHA, check_only=True).compliant is True

    assert main(["bootstrap", "--dir", str(tmp_path), "--ci-sha", "bad"]) == 1
    assert main(["hooks", "install", "--repo", str(tmp_path)]) == 1
    capsys.readouterr()


def test_hooks_drift_detection_and_report(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    hooks_dir = resolve_git_hooks_dir(tmp_path)
    before = install_git_hooks(tmp_path, check_only=True)
    assert before.compliant is False and before.drifted == tuple(HOOK_TEMPLATES.keys())
    assert "FAIL: hooks dir=" in before.format_text()
    assert "\n  " in before.to_json()

    installed = install_git_hooks(tmp_path)
    assert installed.compliant is True and installed.installed == tuple(HOOK_TEMPLATES.keys())
    assert "OK: hooks dir=" in installed.format_text()

    (hooks_dir / "pre-commit").write_text("# drifted\n", encoding="utf-8")
    after = install_git_hooks(tmp_path, check_only=True)
    assert after.compliant is False and after.drifted == ("pre-commit",)


@settings(max_examples=25)
@given(
    hex_char=st.sampled_from(list("0123456789abcdef")),
    bad_len=st.integers(min_value=1, max_value=39),
)
def test_validate_ci_sha_invariants(hex_char: str, bad_len: int) -> None:
    valid = hex_char * 40
    assert validate_ci_sha(valid) == valid
    try:
        validate_ci_sha(hex_char * bad_len)
        raise AssertionError("Expected ValueError")
    except ValueError:
        pass
