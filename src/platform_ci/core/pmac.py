"""Pure stdlib PMaC frontmatter and canonical ID helpers."""

from __future__ import annotations

import re


def parse_frontmatter(text: str) -> dict[str, object]:
    """Parse YAML frontmatter key/value pairs and list entries without external dependencies."""
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data: dict[str, object] = {}
    current_list_key: str | None = None
    for raw_line in parts[1].splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        stripped = raw_line.strip()
        if stripped.startswith("- ") and current_list_key is not None:
            val = stripped[2:].strip().strip("'\"")
            existing = data.setdefault(current_list_key, [])
            if isinstance(existing, list):
                existing.append(val)
            continue
        current_list_key = None
        if ":" not in raw_line:
            continue
        key, raw_val = raw_line.split(":", 1)
        key = key.strip()
        val = raw_val.strip()
        if not val:
            data[key] = []
            current_list_key = key
        elif val.startswith("[") and val.endswith("]"):
            items = [item.strip().strip("'\"") for item in val[1:-1].split(",") if item.strip()]
            data[key] = items
        else:
            data[key] = val.strip("'\"")
    return data


def normalize_id(prefix: str, raw: object) -> str:
    """Normalize an artifact identifier such as '7' or 'task-7' into 'TASK-0007'."""
    val = str(raw or "").strip().strip("'\"")
    if not val:
        return ""
    clean_prefix = prefix.strip().upper()
    match = re.match(rf"^(?:{re.escape(clean_prefix)}-?)?(\d+)$", val, re.IGNORECASE)
    return f"{clean_prefix}-{match.group(1).zfill(4)}" if match else val.upper()


def as_str_list(raw: object) -> list[str]:
    """Coerce a frontmatter scalar or sequence value into a list of non-empty strings."""
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    if isinstance(raw, str) and raw.strip():
        return [raw.strip()]
    return []
