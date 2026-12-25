"""Classify a unified diff as a first-party SHA pin bump (ADR-0016 clause 4)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from platform_ci.core.pins import mask_pin_line, references_owner

LOCKFILE_NAMES: frozenset[str] = frozenset({"uv.lock", "package-lock.json"})
_DIFF_HEADER_RE = re.compile(r"^diff --git a/(?P<a>.+) b/(?P<b>.+)$")
_DISQUALIFYING_HEADERS = (
    "new file mode",
    "deleted file mode",
    "rename from",
    "rename to",
    "copy from",
    "copy to",
    "old mode",
    "new mode",
    "Binary files",
    "GIT binary patch",
)


@dataclass(frozen=True)
class PinBumpVerdict:
    """Whether a diff is pin-only, and why not when it isn't."""

    is_pin_bump: bool
    reason: str = ""


@dataclass
class _FileDiff:
    path: str
    removed: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    disqualified: str = ""


def _parse_unified_diff(diff_text: str) -> list[_FileDiff]:
    files: list[_FileDiff] = []
    current: _FileDiff | None = None
    in_hunk = False
    for raw in diff_text.splitlines():
        header = _DIFF_HEADER_RE.match(raw)
        if header:
            current = _FileDiff(path=header.group("b"))
            files.append(current)
            in_hunk = False
            continue
        if current is None:
            continue
        if not in_hunk:
            if raw.startswith("@@"):
                in_hunk = True
            elif raw.startswith(_DISQUALIFYING_HEADERS):
                current.disqualified = next(h for h in _DISQUALIFYING_HEADERS if raw.startswith(h))
            continue
        if raw.startswith(("@@", "\\")):
            continue
        if raw.startswith("-"):
            current.removed.append(raw[1:])
        elif raw.startswith("+"):
            current.added.append(raw[1:])
    return files


def is_first_party_pin_bump(diff_text: str, owners: Sequence[str]) -> PinBumpVerdict:
    """Return a verdict on whether ``diff_text`` only moves first-party SHA pins.

    ``diff_text`` is ``git diff --unified=0`` output. Lockfiles and ``docs/``
    (which the gate already exempts) are skipped;
    every other changed line must name a configured owner, and per file the
    masked removed lines must match the masked added lines one for one.
    """
    clean_owners = [o.strip() for o in owners if o.strip()]
    if not clean_owners:
        return PinBumpVerdict(False, "no first_party_owners configured")
    files = _parse_unified_diff(diff_text)
    if not files:
        return PinBumpVerdict(False, "empty diff")
    manifests = [
        fd
        for fd in files
        if fd.path.rsplit("/", 1)[-1] not in LOCKFILE_NAMES and not fd.path.startswith("docs/")
    ]
    if not manifests:
        return PinBumpVerdict(False, "lockfile-only change has no first-party pin to justify it")
    for fd in manifests:
        if fd.disqualified:
            return PinBumpVerdict(False, f"{fd.path}: {fd.disqualified}")
        if not fd.removed and not fd.added:
            return PinBumpVerdict(False, f"{fd.path}: no line changes")
        for line in (*fd.removed, *fd.added):
            if not references_owner(line, clean_owners):
                return PinBumpVerdict(False, f"{fd.path}: non-pin line changed: {line.strip()[:80]}")
        if Counter(map(mask_pin_line, fd.removed)) != Counter(map(mask_pin_line, fd.added)):
            return PinBumpVerdict(False, f"{fd.path}: changes beyond SHA pins and tag comments")
    return PinBumpVerdict(True)
