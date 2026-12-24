"""Generated hooks clear inherited git variables before running other commands (TASK-0022)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.scaffold.hooks import (
    HOOK_TEMPLATES,
    UNSET_GIT_ENV,
    UNSET_GIT_ENV_KEEP_INDEX,
    render_pre_push,
)

scenarios("features/hook_git_env.feature")

PROBE_CMD = "git init -q ../probe && git -C ../probe config user.name probe"
TASK = "---\nid: '0001'\ntitle: T\nstatus: Refined\n---\n\n# TASK-0001: T\n"


def _clean_env(extra_path: Path | None = None) -> dict[str, str]:
    """Environment without git repo variables (this suite may itself run inside a hook)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.invalid",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.invalid",
        GIT_CONFIG_NOSYSTEM="1",
    )
    if extra_path is not None:
        env["PATH"] = f"{extra_path}{os.pathsep}{env.get('PATH', '')}"
    return env


def _git(
    cwd: Path, *args: str, env: dict[str, str] | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=check,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
    )


def _uv_shim(tmp_path: Path) -> Path:
    """A `uv` on PATH that runs `uv run platform-ci ...` with this interpreter's platform_ci."""
    shim_dir = tmp_path / "bin"
    shim_dir.mkdir()
    shim = shim_dir / "uv"
    shim.write_text(
        "#!/bin/sh\n"
        '[ "$1" = run ] && shift\n'
        '[ "$1" = platform-ci ] && shift\n'
        f'exec "{sys.executable}" -c "import sys; from platform_ci.cli.main import main; sys.exit(main(sys.argv[1:]))" "$@"\n',
        encoding="utf-8",
    )
    shim.chmod(0o755)
    return shim_dir


def _consumer(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "consumer"
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--no-verify", "-m", "base")
    return repo


def _local_config(repo: Path) -> str:
    return (repo / ".git" / "config").read_text(encoding="utf-8")


def _linked_worktree(tmp_path: Path, repo: Path) -> Path:
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "feat/x", str(wt))
    (wt / "change.txt").write_text("x\n", encoding="utf-8")
    _git(wt, "add", "-A")
    _git(wt, "commit", "-q", "--no-verify", "-m", "change")
    return wt


def _push(tmp_path: Path, wt: Path) -> subprocess.CompletedProcess[str]:
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", str(remote))
    return _git(wt, "push", "-q", str(remote), "feat/x", check=False)


@bdd_given(
    "a consumer repository with platform-ci hooks installed and a pre_push command that runs "
    "git init and git -C <tmp> config in a temp directory",
    target_fixture="repo",
)
def given_probe_consumer(tmp_path: Path) -> Path:
    repo = _consumer(
        tmp_path,
        {
            "pyproject.toml": f"[tool.platform_ci.hooks]\npre_push = [{PROBE_CMD!r}]\n".replace(
                "'", '"'
            )
        },
    )
    assert main(["hooks", "install", "--repo", str(repo)]) == 0
    return repo


@when("the developer pushes from a linked worktree", target_fixture="outcome")
def when_push(tmp_path: Path, repo: Path) -> dict[str, object]:
    wt = _linked_worktree(tmp_path, repo)
    before = (_local_config(repo), _git(repo, "branch", "--list").stdout)
    result = _push(tmp_path, wt)
    return {"before": before, "result": result}


@then("the pre_push command operates only on its temp repository")
def then_probe_isolated(tmp_path: Path, outcome: dict[str, object]) -> None:
    result = outcome["result"]
    assert isinstance(result, subprocess.CompletedProcess) and result.returncode == 0, result
    probe = tmp_path / "probe"
    assert _git(probe, "config", "--local", "user.name").stdout.strip() == "probe"


@then("the consumer's .git/config and branch list are unchanged")
def then_consumer_unchanged(repo: Path, outcome: dict[str, object]) -> None:
    config, branches = outcome["before"]  # type: ignore[misc]
    assert _local_config(repo) == config
    assert "probe" not in _local_config(repo)
    assert _git(repo, "branch", "--list").stdout == branches


def test_pre_push_without_unset_leaks_into_host_repository(tmp_path: Path) -> None:
    """Control: the same probe in a hook that keeps git's variables rewrites the consumer config."""
    repo = given_probe_consumer(tmp_path)
    hooks = repo / ".git" / "hooks"
    (hooks / "pre-push").write_text(
        render_pre_push([PROBE_CMD]).replace(UNSET_GIT_ENV, ""), encoding="utf-8"
    )
    assert _push(tmp_path, _linked_worktree(tmp_path, repo)).returncode == 0
    assert "probe" in _local_config(repo)


def _commit_msg_consumer(tmp_path: Path, commit_msg_hook: str) -> Path:
    repo = _consumer(
        tmp_path,
        {
            "docs/project/backlog/refined/0001-task.md": TASK,
            "docs/project/backlog/complete/.keep": "",
            "docs/guide.md": "v1\n",
        },
    )
    hook = repo / ".git" / "hooks" / "commit-msg"
    hook.write_text(commit_msg_hook, encoding="utf-8")
    hook.chmod(0o755)
    (repo / "docs" / "guide.md").write_text("v2\n", encoding="utf-8")
    return repo


def _commit_all(tmp_path: Path, repo: Path) -> subprocess.CompletedProcess[str]:
    env = _clean_env(_uv_shim(tmp_path))
    return _git(repo, "commit", "-q", "-a", "-m", "docs: tweak guide", env=env, check=False)


@bdd_given(
    "a consumer repository with the platform-ci commit-msg hook installed and a Refined task at HEAD",
    target_fixture="repo",
)
def given_commit_msg_consumer(tmp_path: Path) -> Path:
    return _commit_msg_consumer(tmp_path, HOOK_TEMPLATES["commit-msg"])


@when(
    "the developer runs git commit -a on a docs-only change without a SpecOps-Task trailer",
    target_fixture="commit",
)
def when_commit_all(tmp_path: Path, repo: Path) -> subprocess.CompletedProcess[str]:
    return _commit_all(tmp_path, repo)


@then("the commit-msg gate judges the staged docs-only change and accepts the commit")
def then_commit_accepted(commit: subprocess.CompletedProcess[str]) -> None:
    assert commit.returncode == 0, commit.stderr


def test_commit_msg_without_index_file_misjudges_commit_all(tmp_path: Path) -> None:
    """Control: dropping GIT_INDEX_FILE hides the `commit -a` index, so the gate demands a trailer."""
    hook = HOOK_TEMPLATES["commit-msg"].replace(UNSET_GIT_ENV_KEEP_INDEX, UNSET_GIT_ENV)
    repo = _commit_msg_consumer(tmp_path, hook)
    result = _commit_all(tmp_path, repo)
    assert result.returncode != 0
    assert "SpecOps-Task" in result.stderr


def _body_after_unset(template: str, unset_line: str) -> list[str]:
    lines = template.splitlines()
    assert lines[:2] == ["#!/usr/bin/env sh", "set -eu"]
    return lines[lines.index(unset_line.rstrip("\n")) + 1 :]


def test_every_hook_clears_git_env_before_running_non_git_commands() -> None:
    for name in ("pre-commit", "pre-push"):
        after = _body_after_unset(HOOK_TEMPLATES[name], UNSET_GIT_ENV)
        assert not any("git " in line and "platform-ci" not in line for line in after), name
    assert "GIT_INDEX_FILE" not in UNSET_GIT_ENV_KEEP_INDEX
    assert _body_after_unset(HOOK_TEMPLATES["commit-msg"], UNSET_GIT_ENV_KEEP_INDEX)


command = (
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz -.", min_size=1, max_size=20)
    .map(str.strip)
    .filter(bool)
)


@settings(max_examples=50)
@given(st.lists(command, min_size=1, max_size=6))
def test_rendered_pre_push_clears_env_then_runs_each_command_once_in_order(
    commands: list[str],
) -> None:
    lines = render_pre_push(commands).splitlines()
    assert lines[:3] == ["#!/usr/bin/env sh", "set -eu", UNSET_GIT_ENV.rstrip("\n")]
    assert lines[3:] == commands
