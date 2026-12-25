"""Pure first-party pin rewriting for consumer repositories (ADR-0016 clause 2).

Every edit is a 40-char SHA swap, plus a ``# <tag>`` comment on lines whose
syntax allows one, so the resulting diff always satisfies the
``specops-guard`` first-party pin-bump exemption.
"""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Iterable

from platform_ci.core.pins import SHA_RE, set_tag_comment

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
TAG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
PIN_SURFACE_GLOBS: tuple[str, ...] = (
    ".github/workflows/*.yml",
    ".github/workflows/*.yaml",
    ".github/actions/*.yml",
    ".github/actions/*.yaml",
    "actions/*/action.yml",
    "actions/*/action.yaml",
    "package.json",
    "*/package.json",
    "pyproject.toml",
    "packages/*/pyproject.toml",
    "Dockerfile*",
    "*/Dockerfile*",
)
_YAML_SUFFIXES = (".yml", ".yaml")
_IGNORED_PARTS = frozenset({"node_modules", ".worktrees", "cdk.out", "mutants"})


def repo_pattern(repo: str) -> re.Pattern[str]:
    """Match ``owner/name`` (optionally ``.git``) as a whole repository reference."""
    owner, name = repo.split("/", 1)
    return re.compile(
        rf"(?<![A-Za-z0-9_.-]){re.escape(owner)}/{re.escape(name)}(?:\.git)?(?=[@#/\"'?\s]|$)",
        re.IGNORECASE,
    )


def in_pin_surface(path: str) -> bool:
    """Return True when a repo-relative ``path`` can hold first-party pins.

    ``fnmatch`` lets ``*`` cross ``/``, so ``*/package.json`` matches nested
    packages; dependency and build directories are excluded explicitly.
    """
    if _IGNORED_PARTS.intersection(path.split("/")):
        return False
    return any(fnmatch.fnmatchcase(path, glob) for glob in PIN_SURFACE_GLOBS)


def _comment_allowed(path: str, line: str) -> bool:
    if path.endswith(_YAML_SUFFIXES):
        return line.lstrip().startswith(("uses:", "- uses:"))
    return path.endswith(".toml")


def bump_text(text: str, repo: str, sha: str, tag: str, *, path: str = "") -> str:
    """Point every ``repo`` pin in ``text`` at ``sha``, tagging lines that allow comments."""
    pattern = repo_pattern(repo)
    out: list[str] = []
    for line in text.splitlines(keepends=True):
        if pattern.search(line) and SHA_RE.search(line):
            line = SHA_RE.sub(sha, line)
            if _comment_allowed(path, line):
                line = set_tag_comment(line, tag)
        out.append(line)
    return "".join(out)


def bump_files(
    files: Iterable[tuple[str, str]], repo: str, sha: str, tag: str
) -> dict[str, str]:
    """Return ``{path: new_text}`` for pin-surface files whose text changes."""
    changed: dict[str, str] = {}
    for path, text in files:
        if not in_pin_surface(path):
            continue
        new_text = bump_text(text, repo, sha, tag, path=path)
        if new_text != text:
            changed[path] = new_text
    return changed


def relock_targets(changed_paths: Iterable[str]) -> tuple[tuple[str, ...], bool]:
    """Return (node dirs whose package.json changed, whether any pyproject.toml changed)."""
    node_dirs: set[str] = set()
    python = False
    for path in changed_paths:
        name = path.rsplit("/", 1)[-1]
        if name == "package.json":
            node_dirs.add(path.rsplit("/", 1)[0] if "/" in path else ".")
        elif name == "pyproject.toml":
            python = True
    return tuple(sorted(node_dirs)), python
