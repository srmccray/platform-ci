"""Hooks compatible with spec-ops worktree finish integration commits and TypeScript repos (TASK-0021)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main
from platform_ci.core.config import DEFAULT_PRE_PUSH_COMMANDS, PlatformCiConfig
from platform_ci.scaffold.hooks import HOOK_TEMPLATES, render_hook_templates, render_pre_push
from platform_ci.specops_guard.graph_and_gate import collect_refined_task_ids

TASK = "---\nid: '{id}'\ntitle: T{id}\nstatus: {status}\n---\n\n# TASK-{id}: T\n"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _repo_with_refined_task(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    refined = repo / "docs" / "project" / "backlog" / "refined"
    refined.mkdir(parents=True)
    (repo / "docs" / "project" / "backlog" / "complete").mkdir()
    (refined / "0001-task.md").write_text(
        TASK.format(id="0001", status="Refined"), encoding="utf-8"
    )
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def _stage_integration(repo: Path) -> None:
    """What `spec-ops worktree finish` stages: task refined→complete plus a non-docs change."""
    backlog = repo / "docs" / "project" / "backlog"
    (backlog / "refined" / "0001-task.md").unlink()
    (backlog / "complete" / "0001-task.md").write_text(
        TASK.format(id="0001", status="Complete"), encoding="utf-8"
    )
    (repo / "src.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")


def _verify(repo: Path, message: str, capsys: CaptureFixture[str]) -> int:
    msg = repo / ".git" / "COMMIT_EDITMSG"
    msg.write_text(message, encoding="utf-8")
    rc = main(["specops-guard", "--repo-root", str(repo), "--verify-commit-msg", str(msg)])
    capsys.readouterr()
    return rc


@scenario(
    "features/integration_hooks.feature",
    "commit-msg gate accepts the integration commit that completes its task",
)
def test_commit_msg_accepts_integration_commit() -> None:
    """Bound scenario."""


@bdd_given(
    "a repository whose HEAD has TASK-0001 in backlog/refined/ with status Refined",
    target_fixture="repo",
)
def given_refined_at_head(tmp_path: Path) -> Path:
    return _repo_with_refined_task(tmp_path)


@bdd_given("a staged change that moves TASK-0001 to backlog/complete/ with a non-docs file")
def given_staged_integration(repo: Path) -> None:
    _stage_integration(repo)


@when(
    'a commit message with "SpecOps-Task: TASK-0001" is verified with --verify-commit-msg',
    target_fixture="rcs",
)
def when_verify(repo: Path, capsys: CaptureFixture[str]) -> dict[str, int]:
    return {
        "own": _verify(repo, "feat(task-0001): T\n\nSpecOps-Task: TASK-0001\n", capsys),
        "absent": _verify(repo, "feat(task-0002): T\n\nSpecOps-Task: TASK-0002\n", capsys),
        "missing": _verify(repo, "feat: no trailer\n", capsys),
    }


@then("specops-guard passes, and the same message naming a task absent from refined/ at HEAD fails")
def then_gate(rcs: dict[str, int]) -> None:
    assert rcs == {"own": 0, "absent": 1, "missing": 1}


def test_task_already_complete_at_head_is_rejected(
    tmp_path: Path, capsys: CaptureFixture[str]
) -> None:
    repo = _repo_with_refined_task(tmp_path)
    _stage_integration(repo)
    _git(repo, "commit", "-q", "-m", "integrate")
    (repo / "src.py").write_text("x = 2\n", encoding="utf-8")
    _git(repo, "add", "-A")
    assert _verify(repo, "fix(task-0001): late\n\nSpecOps-Task: TASK-0001\n", capsys) == 1


def test_verify_pr_and_graph_do_not_use_head(tmp_path: Path) -> None:
    repo = _repo_with_refined_task(tmp_path)
    _stage_integration(repo)
    assert collect_refined_task_ids(repo) == set()
    assert collect_refined_task_ids(repo, include_head=True) == {"TASK-0001"}


@scenario(
    "features/integration_hooks.feature", "pre-push hook commands are configurable per repository"
)
def test_pre_push_configurable() -> None:
    """Bound scenario."""


@bdd_given(
    'pyproject.toml with [tool.platform_ci.hooks] pre_push = ["npm test"]', target_fixture="repo"
)
def given_hooks_config(tmp_path: Path) -> Path:
    repo = tmp_path / "ts-repo"
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    (repo / "pyproject.toml").write_text(
        '[tool.platform_ci.hooks]\npre_push = ["npm test"]\n', encoding="utf-8"
    )
    return repo


@when("Dev runs `platform-ci hooks install`", target_fixture="rcs")
def when_install(repo: Path, capsys: CaptureFixture[str]) -> dict[str, int]:
    rcs = {"install": main(["hooks", "install", "--repo", str(repo)])}
    rcs["check"] = main(["hooks", "install", "--repo", str(repo), "--check"])
    (repo / "pyproject.toml").write_text(
        '[tool.platform_ci.hooks]\npre_push = ["npm test", "uv run pytest"]\n', encoding="utf-8"
    )
    rcs["drift"] = main(["hooks", "install", "--repo", str(repo), "--check"])
    capsys.readouterr()
    return rcs


@then("the pre-push hook runs exactly the configured commands and `hooks install --check` passes")
def then_pre_push(repo: Path, rcs: dict[str, int]) -> None:
    assert rcs == {"install": 0, "check": 0, "drift": 1}
    assert (repo / ".git" / "hooks" / "pre-push").read_text(
        encoding="utf-8"
    ) == render_pre_push(["npm test"])


def test_unconfigured_repos_get_byte_identical_default_hooks(tmp_path: Path) -> None:
    assert PlatformCiConfig.from_pyproject(tmp_path).hooks.pre_push == DEFAULT_PRE_PUSH_COMMANDS
    assert render_hook_templates(DEFAULT_PRE_PUSH_COMMANDS) == dict(HOOK_TEMPLATES)
    (tmp_path / "pyproject.toml").write_text(
        "[tool.platform_ci.hooks]\npre_push = []\n", encoding="utf-8"
    )
    assert PlatformCiConfig.from_pyproject(tmp_path).hooks.pre_push == DEFAULT_PRE_PUSH_COMMANDS


command = (
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz -.", min_size=1, max_size=20)
    .map(str.strip)
    .filter(bool)
)


@settings(max_examples=50)
@given(st.lists(command, min_size=1, max_size=6))
def test_rendered_pre_push_runs_each_command_once_in_order(commands: list[str]) -> None:
    rendered = render_pre_push(commands)
    assert rendered.startswith("#!/usr/bin/env sh\nset -eu\nunset GIT_DIR ")
    assert rendered.splitlines()[3:] == commands


def test_head_resolution_uses_filename_ids_and_requires_refined_status(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    refined = repo / "docs" / "project" / "backlog" / "refined"
    refined.mkdir(parents=True)
    (refined / "0003-no-id.md").write_text("---\ntitle: T\nstatus: Refined\n---\n", encoding="utf-8")
    (refined / "0004-wrong-status.md").write_text(TASK.format(id="0004", status="Proposed"), encoding="utf-8")
    (refined / "notes.txt").write_text("status: Refined\n", encoding="utf-8")
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    assert collect_refined_task_ids(repo, include_head=True) == {"TASK-0003"}, "no HEAD yet: working tree only"
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    for md in refined.glob("*"):
        md.unlink()
    assert collect_refined_task_ids(repo) == set()
    assert collect_refined_task_ids(repo, include_head=True) == {"TASK-0003"}


def test_working_tree_resolution_uses_filename_ids(tmp_path: Path) -> None:
    refined = tmp_path / "docs" / "project" / "backlog" / "refined"
    refined.mkdir(parents=True)
    (refined / "0005-no-id.md").write_text("---\nstatus: refined\n---\n", encoding="utf-8")
    (refined / "0006-done.md").write_text("---\nstatus: Complete\n---\n", encoding="utf-8")
    assert collect_refined_task_ids(tmp_path) == {"TASK-0005"}
