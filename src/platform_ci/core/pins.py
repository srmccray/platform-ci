"""Pure helpers for recognizing first-party 40-char SHA pin lines (ADR-0016).

Shared by ``specops_guard`` (which classifies pin-only diffs) and ``release``
(which rewrites pins), so both sides agree on what a pin edit is.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

SHA_RE = re.compile(r"(?<![0-9A-Fa-f])[0-9a-f]{40}(?![0-9A-Fa-f])")
SHA_MASK = "<SHA>"
_TAG_COMMENT_RE = re.compile(r"\s+#\s*[A-Za-z0-9._-]+\s*$")
_NAME_CHARS = r"A-Za-z0-9_.-"


def is_sha(value: str) -> bool:
    """Return True when ``value`` is exactly one lowercase 40-char hex commit SHA."""
    return SHA_RE.fullmatch(value) is not None


def references_owner(line: str, owners: Sequence[str]) -> bool:
    """Return True when ``line`` names a ``<owner>/<repo>`` for any configured owner."""
    for owner in owners:
        owner = owner.strip()
        if not owner:
            continue
        pattern = rf"(?<![{_NAME_CHARS}]){re.escape(owner)}/[{_NAME_CHARS}]+"
        if re.search(pattern, line, flags=re.IGNORECASE):
            return True
    return False


def mask_pin_line(line: str) -> str:
    """Mask every 40-char SHA and drop a trailing ``# <tag>`` comment.

    Two pin lines that differ only in the commit they pin, or in the version
    comment beside it, mask to the same string.
    """
    masked = SHA_RE.sub(SHA_MASK, line.rstrip("\r\n"))
    return _TAG_COMMENT_RE.sub("", masked).rstrip()


def set_tag_comment(line: str, tag: str) -> str:
    """Replace or append a trailing ``# <tag>`` comment, keeping the line ending."""
    body = line.rstrip("\r\n")
    ending = line[len(body) :]
    return f"{_TAG_COMMENT_RE.sub('', body).rstrip()} # {tag}{ending}"
