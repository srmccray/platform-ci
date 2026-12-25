"""Worktree-safe git hook installer and drift verifier for SpecOps repositories."""

from __future__ import annotations

import json
import os
import stat
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from platform_ci.core.config import DEFAULT_PRE_PUSH_COMMANDS

_GIT_REPO_VARS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
)
# Git runs hooks with these set; any command that creates its own repositories
# (a consumer test suite, ``git init`` in a temp dir) would otherwise act on the
# host repository. Commands that need git rediscover it from the work-tree root.
UNSET_GIT_ENV = "unset " + " ".join((*_GIT_REPO_VARS, "GIT_INDEX_FILE")) + "\n"
# commit-msg keeps GIT_INDEX_FILE: `specops-guard --verify-commit-msg` reads
# `git diff --cached`, which must see the temporary index of `git commit -a`.
UNSET_GIT_ENV_KEEP_INDEX = "unset " + " ".join(_GIT_REPO_VARS) + "\n"

_SHEBANG = "#!/usr/bin/env sh\nset -eu\n"


def render_pre_push(commands: Sequence[str]) -> str:
    """Render the pre-push hook running each command in order (fail-fast), git env cleared."""
    return _SHEBANG + UNSET_GIT_ENV + "".join(f"{c}\n" for c in commands)


HOOK_TEMPLATES: Mapping[str, str] = {
    "pre-commit": (
        _SHEBANG
        + "BRANCH=$(git symbolic-ref --short HEAD 2>/dev/null || git rev-parse --abbrev-ref HEAD 2>/dev/null || true)\n"
        "STAGED=$(git diff --cached --name-only 2>/dev/null || true)\n"
        "STAGED_SH=$(git diff --cached --name-only --diff-filter=ACM 2>/dev/null | grep '\\.sh$' || true)\n"
        + UNSET_GIT_ENV
        + 'case "$BRANCH" in\n'
        "    main|master|chore/*|sync/*)\n"
        "        ;;\n"
        "    *)\n"
        "        STAGED_BACKLOG=$(printf '%s\\n' \"$STAGED\" | grep '^docs/project/backlog/' || true)\n"
        '        if [ -n "$STAGED_BACKLOG" ]; then\n'
        '            echo "Invariant Violation (ADR-0005): Feature branches must not modify docs/project/backlog/." >&2\n'
        "            exit 1\n"
        "        fi\n"
        "        ;;\n"
        "esac\n"
        "if printf '%s\\n' \"$STAGED\" | grep -q -E '^(uv\\.lock|pyproject\\.toml)$'; then\n"
        "    uv lock --check\n"
        "fi\n"
        "for sh_file in $STAGED_SH; do\n"
        '    if [ -f "$sh_file" ] && ! bash -n "$sh_file"; then\n'
        '        echo "Shell Syntax Violation: $sh_file failed bash -n." >&2\n'
        "        exit 1\n"
        "    fi\n"
        "done\n"
        "uv run platform-ci invariants --all\n"
        "uv run platform-ci supply-chain\n"
        "uv run platform-ci specops-guard --check-graph --no-require-prs\n"
    ),
    "commit-msg": (
        _SHEBANG
        + UNSET_GIT_ENV_KEEP_INDEX
        + 'uv run platform-ci specops-guard --verify-commit-msg "$1"\n'
    ),
    "pre-push": render_pre_push(DEFAULT_PRE_PUSH_COMMANDS),
}


def render_hook_templates(pre_push: Sequence[str] | None = None) -> dict[str, str]:
    """Hook templates with a configurable pre-push; ``None`` keeps the default template."""
    templates = dict(HOOK_TEMPLATES)
    if pre_push is not None:
        templates["pre-push"] = render_pre_push(pre_push)
    return templates


@dataclass(frozen=True)
class HooksReport:
    """Outcome of installing or verifying git hooks."""

    hooks_dir: str
    compliant: bool
    installed: tuple[str, ...]
    drifted: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "hooks_dir": self.hooks_dir,
            "compliant": self.compliant,
            "installed": list(self.installed),
            "drifted": list(self.drifted),
        }

    def to_json(self) -> str:
        """Serialize report to pretty-printed JSON."""
        return json.dumps(self.to_dict(), indent=2)

    def format_text(self) -> str:
        """Format report as a single diagnostic summary line."""
        status = "OK" if self.compliant else "FAIL"
        return (
            f"{status}: hooks dir={self.hooks_dir} "
            f"(installed={len(self.installed)}, drifted={list(self.drifted)})"
        )


def resolve_git_hooks_dir(repo_dir: Path) -> Path:
    """Resolve the active git hooks directory, supporting main checkouts and git worktrees."""
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "--git-path", "hooks"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise ValueError(f"Not a git repository: {repo_dir}")
    raw = Path(proc.stdout.strip())
    return raw if raw.is_absolute() else (repo_dir / raw).resolve()


def _is_executable(path: Path) -> bool:
    return bool(path.stat().st_mode & stat.S_IXUSR)


def install_git_hooks(
    repo_dir: Path,
    *,
    check_only: bool = False,
    pre_push: Sequence[str] | None = None,
) -> HooksReport:
    """Install or verify pre-commit, commit-msg, and pre-push hooks in repo_dir.

    ``pre_push`` defaults to ``[tool.platform_ci.hooks] pre_push`` in repo_dir's
    pyproject.toml (itself defaulting to the Python toolchain commands).
    """
    from platform_ci.core.config import PlatformCiConfig

    hooks_dir = resolve_git_hooks_dir(repo_dir)
    commands = pre_push if pre_push is not None else PlatformCiConfig.from_pyproject(repo_dir).hooks.pre_push
    templates = render_hook_templates(commands)
    installed: list[str] = []
    drifted: list[str] = []

    if not check_only:
        hooks_dir.mkdir(parents=True, exist_ok=True)

    for name, content in templates.items():
        target = hooks_dir / name
        matches = (
            target.is_file()
            and target.read_text(encoding="utf-8") == content
            and _is_executable(target)
        )
        if check_only:
            if matches:
                installed.append(name)
            else:
                drifted.append(name)
        else:
            if not matches:
                target.write_text(content, encoding="utf-8")
                os.chmod(target, 0o755)
            installed.append(name)

    return HooksReport(
        hooks_dir=str(hooks_dir),
        compliant=len(drifted) == 0,
        installed=tuple(installed),
        drifted=tuple(drifted),
    )
