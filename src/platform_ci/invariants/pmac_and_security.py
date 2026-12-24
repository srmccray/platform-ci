"""PMaC IDs, registries, PRIORITY.md sync, links, CSS tokens, and secret checks."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from platform_ci.core import (
    CheckReport,
    Finding,
    InvariantsConfig,
    PlatformCiConfig,
    parse_frontmatter,
)
from platform_ci.invariants.architecture import (
    check_bounded_context_dag,
    check_ddd_purity,
    check_file_limits,
)

_ARTIFACT_GROUPS = ("adrs", "product", "backlog", "user_stories")
_FILENAME_NUM_RE = re.compile(r"^(adr|prd|us)-(\d{4})-", re.IGNORECASE)
_MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "file://", "#")
_SECRET_SCAN_EXTS = frozenset(
    {".py", ".ts", ".tsx", ".js", ".mjs", ".css", ".html", ".json", ".yml", ".yaml", ".toml"}
)
_SECRET_IGNORE_NAMES = frozenset({"package-lock.json", "uv.lock"})
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github-pat", re.compile(r"ghp_[A-Za-z0-9]{36}")),
)
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_DEF_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:")
_CSS_VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)")


def check_artifact_ids(root: Path) -> list[Finding]:
    """Verify frontmatter IDs are unique within each PMaC artifact group."""
    findings: list[Finding] = []
    docs_proj = root / "docs" / "project"
    for group in _ARTIFACT_GROUPS:
        group_dir = docs_proj / group
        if not group_dir.is_dir():
            continue
        seen: dict[str, list[Path]] = {}
        for md in sorted(group_dir.rglob("*.md")):
            fm = parse_frontmatter(md.read_text(encoding="utf-8"))
            aid = str(fm.get("id", "")).strip()
            if aid:
                seen.setdefault(aid, []).append(md)
        for aid, paths in sorted(seen.items()):
            if len(paths) > 1:
                rel_list = [p.relative_to(root).as_posix() for p in paths]
                findings.append(
                    Finding(
                        check="artifact-ids",
                        severity="error",
                        path=rel_list[0],
                        message=f"Duplicate ID {aid} in {group}: {rel_list}",
                    )
                )
    return findings


def check_registries_and_priority(root: Path) -> list[Finding]:
    """Verify REGISTRY.md files and backlog/PRIORITY.md match files on disk."""
    findings: list[Finding] = []
    docs_proj = root / "docs" / "project"
    registry_specs = (
        ("adrs", "ADR", ("accepted",)),
        ("product", "PRD", ("idea", "shaped", "accepted", "shipped")),
        ("user_stories", "US", ("accepted",)),
    )
    for group, prefix, subdirs in registry_specs:
        gdir = docs_proj / group
        reg_file = gdir / "REGISTRY.md"
        reg_text = reg_file.read_text(encoding="utf-8") if reg_file.is_file() else ""
        for sub in subdirs:
            sdir = gdir / sub
            if not sdir.is_dir():
                continue
            for md in sorted(sdir.glob(f"{prefix.lower()}-*.md")):
                match = _FILENAME_NUM_RE.match(md.name)
                if match and f"{prefix}-{match.group(2)}" not in reg_text:
                    findings.append(
                        Finding(
                            check="registries",
                            severity="error",
                            path=md.relative_to(root).as_posix(),
                            message=f"Missing {prefix}-{match.group(2)} in {group}/REGISTRY.md",
                        )
                    )

    backlog = docs_proj / "backlog"
    prio_file = backlog / "PRIORITY.md"
    if prio_file.is_file():
        indexed = {
            f"TASK-{num.zfill(4)}"
            for num in re.findall(
                r"TASK-0*(\d+)", prio_file.read_text(encoding="utf-8"), re.IGNORECASE
            )
        }
        on_disk: set[str] = set()
        for sub in ("refined", "proposed", "complete"):
            sdir = backlog / sub
            if sdir.is_dir():
                for md in sorted(sdir.glob("*.md")):
                    stem = md.stem.split("-")[0]
                    if stem.isdigit():
                        on_disk.add(f"TASK-{stem.zfill(4)}")
        for missing in sorted(on_disk - indexed):
            findings.append(
                Finding(
                    check="registries",
                    severity="error",
                    path="docs/project/backlog/PRIORITY.md",
                    message=f"Unindexed task in PRIORITY.md: {missing}",
                )
            )
        for orphan in sorted(indexed - on_disk):
            findings.append(
                Finding(
                    check="registries",
                    severity="error",
                    path="docs/project/backlog/PRIORITY.md",
                    message=f"Missing task file for PRIORITY.md: {orphan}",
                )
            )
    return findings


def check_markdown_links(root: Path) -> list[Finding]:
    """Verify relative Markdown links under docs/ resolve to existing files."""
    findings: list[Finding] = []
    docs_dir = root / "docs"
    if not docs_dir.is_dir():
        return findings
    for md in sorted(docs_dir.rglob("*.md")):
        in_fence = False
        rel_posix = md.relative_to(root).as_posix()
        for line_no, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for target in _MD_LINK_RE.findall(line):
                if target.startswith(_EXTERNAL_PREFIXES):
                    continue
                clean = target.split("#", 1)[0].split("?", 1)[0].rstrip("/")
                if (
                    clean in ("visualizer", "openapi.json")
                    or clean.endswith(("/visualizer", "/openapi.json"))
                ):
                    continue
                if clean and not (md.parent / clean).resolve().exists():
                    findings.append(
                        Finding(
                            check="links",
                            severity="error",
                            path=rel_posix,
                            line=line_no,
                            message=f"Broken relative link: {target}",
                        )
                    )
    return findings


def check_css_custom_properties(
    root: Path, config: InvariantsConfig | None = None
) -> list[Finding]:
    """Fail if any var(--token) in configured css_styles_dir/*.css is undefined."""
    cfg = config or InvariantsConfig()
    styles_dir = root / cfg.css_styles_dir
    if not styles_dir.is_dir():
        return []
    css_files = sorted(styles_dir.glob("*.css"))
    stripped: dict[Path, str] = {}
    defined: set[str] = set()
    for css_file in css_files:
        clean = _CSS_COMMENT_RE.sub("", css_file.read_text(encoding="utf-8"))
        stripped[css_file] = clean
        defined.update(_CSS_DEF_RE.findall(clean))
    findings: list[Finding] = []
    for css_file, clean in stripped.items():
        rel_posix = css_file.relative_to(root).as_posix()
        for match in _CSS_VAR_RE.finditer(clean):
            token = match.group(1)
            if token not in defined:
                line_no = clean[: match.start()].count("\n") + 1
                findings.append(
                    Finding(
                        check="css",
                        severity="error",
                        path=rel_posix,
                        line=line_no,
                        message=f"Undefined CSS custom property '{token}'",
                    )
                )
    return findings


def check_secrets(root: Path, config: InvariantsConfig | None = None) -> list[Finding]:
    """Scan configured source_roots and .github for leaked credential patterns."""
    cfg = config or InvariantsConfig()
    findings: list[Finding] = []
    scan_roots = list(dict.fromkeys([*cfg.source_roots, ".github"]))
    for folder in scan_roots:
        base = root / folder
        if not base.is_dir():
            continue
        for file_path in sorted(base.rglob("*")):
            rel = file_path.relative_to(root)
            if (
                not file_path.is_file()
                or file_path.suffix not in _SECRET_SCAN_EXTS
                or file_path.name in _SECRET_IGNORE_NAMES
                or any(part in cfg.ignore_dirs for part in rel.parts)
            ):
                continue
            rel_posix = rel.as_posix()
            text = file_path.read_text(encoding="utf-8", errors="replace")
            for line_no, line in enumerate(text.splitlines(), 1):
                for label, pattern in _SECRET_PATTERNS:
                    if pattern.search(line):
                        findings.append(
                            Finding(
                                check="secrets",
                                severity="error",
                                path=rel_posix,
                                line=line_no,
                                message=f"Secret pattern matched ({label})",
                            )
                        )
    return findings


def run_all_invariants(
    root: Path,
    config: InvariantsConfig | None = None,
    *,
    selected: frozenset[str] | None = None,
    strict_warnings: bool = False,
) -> CheckReport:
    """Run selected (or all) invariant checks and return an aggregated CheckReport."""
    cfg = config or PlatformCiConfig.from_pyproject(root).invariants
    all_checks: dict[str, Callable[[], list[Finding]]] = {
        "file-limits": lambda: check_file_limits(root, cfg),
        "ddd": lambda: check_ddd_purity(root, cfg),
        "dag": lambda: check_bounded_context_dag(root, cfg),
        "ids": lambda: check_artifact_ids(root),
        "registries": lambda: check_registries_and_priority(root),
        "links": lambda: check_markdown_links(root),
        "css": lambda: check_css_custom_properties(root, cfg),
        "secrets": lambda: check_secrets(root, cfg),
    }
    active = selected if selected else frozenset(all_checks)
    findings: list[Finding] = []
    for name, fn in all_checks.items():
        if name in active:
            findings.extend(fn())
    return CheckReport(
        name="invariants",
        findings=tuple(findings),
        strict_warnings=strict_warnings,
    )
