"""Pure semantic-version arithmetic driven by conventional commits (ADR-0016 clause 1)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

BUMP_LEVELS: tuple[str, ...] = ("patch", "minor", "major")
_SUBJECT_RE = re.compile(r"^(?P<type>[A-Za-z]+)(?:\([^()\r\n]*\))?(?P<bang>!)?:\s*\S")
_BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)
_PATCH_TYPES = frozenset({"fix", "perf", "revert"})


@dataclass(frozen=True, order=True)
class Version:
    """A MAJOR.MINOR.PATCH release version."""

    major: int
    minor: int
    patch: int

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"

    def bump(self, level: str) -> Version:
        """Return the next version for ``level`` (major also applies below 1.0.0)."""
        if level == "major":
            return Version(self.major + 1, 0, 0)
        if level == "minor":
            return Version(self.major, self.minor + 1, 0)
        if level == "patch":
            return Version(self.major, self.minor, self.patch + 1)
        raise ValueError(f"unknown bump level: {level!r}")


def parse_version(text: str) -> Version | None:
    """Parse ``X.Y.Z`` (no prefix); return None when it isn't one."""
    match = re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", text.strip())
    if not match:
        return None
    return Version(int(match.group(1)), int(match.group(2)), int(match.group(3)))


def parse_tag(tag: str, prefix: str) -> Version | None:
    """Parse ``<prefix>X.Y.Z``; return None for other tags."""
    if not tag.startswith(prefix):
        return None
    return parse_version(tag[len(prefix) :])


def format_tag(version: Version, prefix: str) -> str:
    """Render ``version`` as a tag with ``prefix``."""
    return f"{prefix}{version}"


def latest_tag(tags: Iterable[str], prefix: str) -> tuple[str, Version] | None:
    """Return the highest ``<prefix>X.Y.Z`` tag and its version, ignoring other tags."""
    best: tuple[str, Version] | None = None
    for tag in tags:
        version = parse_tag(tag.strip(), prefix)
        if version is not None and (best is None or version > best[1]):
            best = (tag.strip(), version)
    return best


def classify_commit(message: str) -> str | None:
    """Return the bump level a conventional commit message calls for, if any."""
    lines = message.strip().splitlines()
    if not lines:
        return None
    subject = _SUBJECT_RE.match(lines[0].strip())
    if _BREAKING_FOOTER_RE.search(message) or (subject and subject.group("bang")):
        return "major"
    if subject is None:
        return None
    kind = subject.group("type").lower()
    if kind == "feat":
        return "minor"
    if kind in _PATCH_TYPES:
        return "patch"
    return None


def highest_bump(messages: Iterable[str]) -> str | None:
    """Return the largest bump level across ``messages``, or None when nothing releases."""
    levels = [level for level in map(classify_commit, messages) if level is not None]
    if not levels:
        return None
    return max(levels, key=BUMP_LEVELS.index)


def next_version(
    current: Version | None, messages: Sequence[str], initial: Version
) -> tuple[Version, str] | None:
    """Return the next version and bump level, or None when no commit releases.

    With no previous release, the first release is ``initial``.
    """
    level = highest_bump(messages)
    if level is None:
        return None
    if current is None:
        return initial, level
    return current.bump(level), level
