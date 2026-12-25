"""Managed pre-commit hook accepts spec-ops worktree finish integration commits (TASK-0025)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.scaffold.hooks import install_git_hooks, render_hook_templates
from platform_ci.specops_guard.graph_and_gate import check_specops_graph

scenarios("features/worktree_finish_hooks.feature")

_TASK = (
    "---\nid: '{id}'\ntitle: T{id}\nstatus: {status}\n"
    "{prs}"
    "governing_adrs: [{adr}]\ngoverning_prds: [PRD-0001]\ngoverning_stories: [US-0001]\n---\n\n"
    "# TASK-{id}: T\n"
)


def _clean_env(extra_path: Path | None = None) -> dict[str, str]:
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
    shim_dir = tmp_path / "bin"
    shim_dir.mkdir(exist_ok=True)
    shim = shim_dir / "uv"
    shim.write_text(
        "#!/bin/sh\n"
        '[ "$1" = run ] && shift\n'
        '[ "$1" = platform-ci ] && shift\n'
        f'exec "{sys.executable}" -c "import sys; from platform_ci.cli.main import main; '
        'sys.exit(main(sys.argv[1:]))" "$@"\n',
        encoding="utf-8",
    )
    shim.chmod(0o755)
    return shim_dir


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _seed_consumer_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "consumer"
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    _write(
        repo / "pyproject.toml",
        '[project]\nname = "svc"\nversion = "0.1.0"\ndependencies = []\n'
        '[tool.platform_ci.invariants]\nsource_roots = ["src"]\nbc_names = ["core"]\n'
        '[tool.platform_ci.supply_chain]\nnode_dirs = []\n',
    )
    _write(repo / "docs/project/user_stories/PERSONAS.md", "# Personas\n\n## 1. Dev — Dev\n")
    _write(repo / "docs/project/adrs/accepted/adr-0001-a.md", "# ADR-0001: A\n")
    _write(repo / "docs/project/adrs/REGISTRY.md", "ADR-0001\n")
    _write(
        repo / "docs/project/product/accepted/prd-0001-p.md",
        "---\nid: '0001'\ntarget_persona: Dev\n---\n- US-0001\n- TASK-0001\n",
    )
    _write(repo / "docs/project/product/REGISTRY.md", "PRD-0001\n")
    _write(
        repo / "docs/project/user_stories/accepted/us-0001-s.md",
        "---\nid: '0001'\npersona: Dev\ngoverning_prd: PRD-0001\n---\n"
        "```gherkin\nScenario: S\n  Given a\n  When b\n  Then c\n```\n",
    )
    _write(repo / "docs/project/user_stories/REGISTRY.md", "US-0001\n")
    _write(
        repo / "docs/project/backlog/refined/0001-task.md",
        _TASK.format(id="0001", status="Refined", prs="", adr="ADR-0001"),
    )
    _write(repo / "docs/project/backlog/complete/.keep", "")
    _write(repo / "docs/project/backlog/PRIORITY.md", "- TASK-0001\n")
    _write(repo / "docs/project/backlog/ROADMAP.md", "# Roadmap\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--no-verify", "-m", "base")
    assert main(["hooks", "install", "--repo", str(repo)]) == 0
    return repo


def _prepare_squash_merge(
    repo: Path, *, adr: str = "ADR-0001", prs: str = ""
) -> None:
    _git(repo, "checkout", "-q", "-b", "feat/TASK-0001")
    _write(repo / "src/core/mod.py", "X = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--no-verify", "-m", "feat(task-0001): add mod\n\nSpecOps-Task: TASK-0001")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--squash", "feat/TASK-0001")
    (repo / "docs/project/backlog/refined/0001-task.md").unlink()
    _write(
        repo / "docs/project/backlog/complete/0001-task.md",
        _TASK.format(id="0001", status="Complete", prs=prs, adr=adr),
    )
    _git(repo, "add", "-A")


@bdd_given(
    "a consumer with platform-ci hooks installed and require_prs_on_complete = true",
    target_fixture="ctx",
)
def given_consumer(tmp_path: Path) -> dict[str, object]:
    return {"repo": _seed_consumer_repo(tmp_path), "shim": _uv_shim(tmp_path)}


@when("Dev runs uv run spec-ops worktree finish --task-id TASK-XXXX")
def when_finish(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo = ctx["repo"]
    shim = ctx["shim"]
    assert isinstance(repo, Path) and isinstance(shim, Path)
    _prepare_squash_merge(repo)
    commit_res = _git(
        repo,
        "commit",
        "-q",
        "-m",
        "feat(task-0001): add mod\n\nSpecOps-Task: TASK-0001",
        env=_clean_env(shim),
        check=False,
    )
    ctx["commit_res"] = commit_res
    ctx["ci_before_prs"] = main(["specops-guard", "--repo-root", str(repo), "--check-graph"])
    sha = _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    _write(
        repo / "docs/project/backlog/complete/0001-task.md",
        _TASK.format(id="0001", status="Complete", prs=f'prs: ["commit:{sha}"]\n', adr="ADR-0001"),
    )
    ctx["ci_after_prs"] = main(["specops-guard", "--repo-root", str(repo), "--check-graph"])
    capsys.readouterr()


@then("the squash commit on main passes pre-commit and commit-msg")
def then_commit_passed(ctx: dict[str, object]) -> None:
    res = ctx["commit_res"]
    assert isinstance(res, subprocess.CompletedProcess)
    assert res.returncode == 0, res.stderr


@then("specops-guard --check-graph in CI still requires prs metadata on complete tasks")
def then_ci_requires_prs(ctx: dict[str, object]) -> None:
    assert ctx["ci_before_prs"] == 1
    assert ctx["ci_after_prs"] == 0


def test_control_without_no_require_prs_rejects_squash_commit(
    tmp_path: Path, capsys: CaptureFixture[str]
) -> None:
    repo = _seed_consumer_repo(tmp_path)
    shim = _uv_shim(tmp_path)
    pre_commit = repo / ".git" / "hooks" / "pre-commit"
    pre_commit.write_text(
        pre_commit.read_text(encoding="utf-8").replace(" --no-require-prs", ""),
        encoding="utf-8",
    )
    _prepare_squash_merge(repo)
    res = _git(
        repo,
        "commit",
        "-q",
        "-m",
        "feat(task-0001): add mod\n\nSpecOps-Task: TASK-0001",
        env=_clean_env(shim),
        check=False,
    )
    capsys.readouterr()
    assert res.returncode != 0
    assert "missing prs:" in res.stderr


def test_genuine_graph_or_trailer_violation_still_fails_hooks(
    tmp_path: Path, capsys: CaptureFixture[str]
) -> None:
    repo = _seed_consumer_repo(tmp_path)
    shim = _uv_shim(tmp_path)
    _prepare_squash_merge(repo, adr="ADR-9999")
    bad_graph = _git(
        repo,
        "commit",
        "-q",
        "-m",
        "feat(task-0001): add mod\n\nSpecOps-Task: TASK-0001",
        env=_clean_env(shim),
        check=False,
    )
    assert bad_graph.returncode != 0
    assert "ADR-9999" in bad_graph.stderr

    _write(
        repo / "docs/project/backlog/complete/0001-task.md",
        _TASK.format(id="0001", status="Complete", prs="", adr="ADR-0001"),
    )
    _git(repo, "add", "-A")
    bad_msg = _git(
        repo,
        "commit",
        "-q",
        "-m",
        "feat: missing trailer",
        env=_clean_env(shim),
        check=False,
    )
    capsys.readouterr()
    assert bad_msg.returncode != 0
    assert "SpecOps-Task" in bad_msg.stderr


def test_hooks_install_detects_and_repairs_non_executable_hook(tmp_path: Path) -> None:
    repo = _seed_consumer_repo(tmp_path)
    target = repo / ".git" / "hooks" / "pre-commit"
    os.chmod(target, 0o644)
    chk = install_git_hooks(repo, check_only=True)
    assert chk.compliant is False and chk.drifted == ("pre-commit",)
    fixed = install_git_hooks(repo)
    assert fixed.compliant is True
    assert install_git_hooks(repo, check_only=True).compliant is True


_cmd = (
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz -.", min_size=1, max_size=20)
    .map(str.strip)
    .filter(bool)
)


@settings(max_examples=30)
@given(st.lists(_cmd, min_size=1, max_size=5))
def test_rendered_pre_commit_defers_prs_check_only(commands: list[str]) -> None:
    pre_commit = render_hook_templates(commands)["pre-commit"]
    assert pre_commit.endswith("uv run platform-ci specops-guard --check-graph --no-require-prs\n")


@settings(max_examples=25)
@given(st.lists(st.booleans(), min_size=1, max_size=6))
def test_no_require_prs_matches_exact_prs_omission_count(has_prs: list[bool]) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _write(root / "docs/project/user_stories/PERSONAS.md", "# P\n\n## 1. Dev — Dev\n")
        _write(root / "docs/project/adrs/accepted/adr-0001-a.md", "# ADR-0001: A\n")
        _write(
            root / "docs/project/product/accepted/prd-0001-p.md",
            "---\nid: '0001'\ntarget_persona: Dev\n---\n- US-0001\n- TASK-0001\n",
        )
        _write(
            root / "docs/project/user_stories/accepted/us-0001-s.md",
            "---\nid: '0001'\npersona: Dev\ngoverning_prd: PRD-0001\n---\n"
            "```gherkin\nScenario: S\n  Given a\n  When b\n  Then c\n```\n",
        )
        for idx, present in enumerate(has_prs, start=1):
            tid = f"{idx:04d}"
            prs = 'prs: ["#1"]\n' if present else ""
            _write(
                root / f"docs/project/backlog/complete/{tid}-t.md",
                _TASK.format(id=tid, status="Complete", prs=prs, adr="ADR-0001"),
            )
        assert check_specops_graph(root, require_prs_on_complete=False) == []
        findings = check_specops_graph(root, require_prs_on_complete=True)
        missing_count = sum(1 for p in has_prs if not p)
        assert len(findings) == missing_count
