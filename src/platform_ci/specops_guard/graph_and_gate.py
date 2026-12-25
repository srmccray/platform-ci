"""Bidirectional SpecOps PMaC graph verifier and active Refined task gate."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from platform_ci.core import Finding, as_str_list, normalize_id, parse_frontmatter
from platform_ci.specops_guard.pin_bump import is_first_party_pin_bump

_PERSONA_HEADING_RE = re.compile(r"^##\s+(?:\d+\.\s+)?([A-Za-z0-9_-]+)\s+[—-]", re.MULTILINE)
_ADR_FILE_RE = re.compile(r"^adr-(\d+)-", re.IGNORECASE)
_ADR_HEADING_RE = re.compile(r"^#\s*ADR-(\d+)\b", re.IGNORECASE | re.MULTILINE)
_PRD_FILE_RE = re.compile(r"^prd-(\d+)-", re.IGNORECASE)
_US_FILE_RE = re.compile(r"^us-(\d+)-", re.IGNORECASE)
_TASK_FILE_RE = re.compile(r"^(\d+)-")
_GHERKIN_BLOCK_RE = re.compile(r"```gherkin\b.*?Scenario:", re.DOTALL)
_TASK_TRAILER_RE = re.compile(r"^\s*SpecOps-Task:\s*([A-Za-z0-9_-]+)\s*$", re.IGNORECASE | re.MULTILINE)


def load_personas(docs_proj: Path) -> set[str]:
    """Load registered persona names from docs/project/user_stories/PERSONAS.md."""
    personas_file = docs_proj / "user_stories" / "PERSONAS.md"
    if not personas_file.is_file():
        return set()
    text = personas_file.read_text(encoding="utf-8")
    return {match.group(1).strip() for match in _PERSONA_HEADING_RE.finditer(text)}


def collect_adr_ids(docs_proj: Path) -> set[str]:
    """Collect normalized ADR-XXXX identifiers from docs/project/adrs/accepted/*.md."""
    adr_dir = docs_proj / "adrs" / "accepted"
    if not adr_dir.is_dir():
        return set()
    ids: set[str] = set()
    for md in sorted(adr_dir.glob("*.md")):
        if md.name.upper() == "REGISTRY.MD":
            continue
        text = md.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        raw_id = fm.get("id")
        if raw_id:
            ids.add(normalize_id("ADR", raw_id))
            continue
        if file_match := _ADR_FILE_RE.match(md.name):
            ids.add(normalize_id("ADR", file_match.group(1)))
            continue
        if head_match := _ADR_HEADING_RE.search(text):
            ids.add(normalize_id("ADR", head_match.group(1)))
    return ids


def _extract_doc_id(prefix: str, path: Path, fm: dict[str, object], pattern: re.Pattern[str]) -> str:
    raw_id = fm.get("id")
    if raw_id:
        return normalize_id(prefix, raw_id)
    if match := pattern.match(path.name):
        return normalize_id(prefix, match.group(1))
    return ""


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def check_specops_graph(root: Path, *, require_prs_on_complete: bool = True) -> list[Finding]:
    """Verify bidirectional Persona -> PRD -> Story -> Task -> ADR graph integrity."""
    findings: list[Finding] = []
    docs_proj = root / "docs" / "project"
    personas = load_personas(docs_proj)
    if not personas:
        findings.append(
            Finding(
                check="specops-graph",
                path="docs/project/user_stories/PERSONAS.md",
                message="PERSONAS.md missing or defines no personas.",
            )
        )

    adr_ids = collect_adr_ids(docs_proj)
    prd_ids: set[str] = set()
    for sub in ("accepted", "shipped"):
        prd_dir = docs_proj / "product" / sub
        if not prd_dir.is_dir():
            continue
        for md in sorted(prd_dir.glob("*.md")):
            text = md.read_text(encoding="utf-8")
            fm = parse_frontmatter(text)
            prd_id = _extract_doc_id("PRD", md, fm, _PRD_FILE_RE)
            if prd_id:
                prd_ids.add(prd_id)
            target_personas = [
                part.strip()
                for raw in as_str_list(
                    fm.get("target_persona") or fm.get("persona") or fm.get("personas")
                )
                for part in raw.split(",")
                if part.strip()
            ]
            for person in target_personas:
                if personas and person not in personas:
                    findings.append(
                        Finding(
                            check="specops-graph",
                            path=_rel(root, md),
                            message=f"{prd_id or md.name} references unregistered persona '{person}'.",
                        )
                    )
            if not re.search(r"\bus-\d+\b", text, re.IGNORECASE):
                findings.append(
                    Finding(
                        check="specops-graph",
                        path=_rel(root, md),
                        message=f"{prd_id or md.name} has no linked user story (us-).",
                    )
                )
            if "/backlog/" not in text and not re.search(r"\bTASK-\d+\b", text, re.IGNORECASE):
                findings.append(
                    Finding(
                        check="specops-graph",
                        path=_rel(root, md),
                        message=f"{prd_id or md.name} has no linked backlog task (/backlog/).",
                    )
                )

    story_ids: set[str] = set()
    stories_dir = docs_proj / "user_stories" / "accepted"
    if stories_dir.is_dir():
        for md in sorted(stories_dir.glob("*.md")):
            text = md.read_text(encoding="utf-8")
            fm = parse_frontmatter(text)
            us_id = _extract_doc_id("US", md, fm, _US_FILE_RE)
            if us_id:
                story_ids.add(us_id)
            story_personas = [
                part.strip()
                for raw in as_str_list(fm.get("persona"))
                for part in raw.split(",")
                if part.strip()
            ]
            for person in story_personas:
                if personas and person not in personas:
                    findings.append(
                        Finding(
                            check="specops-graph",
                            path=_rel(root, md),
                            message=f"{us_id or md.name} references unregistered persona '{person}'.",
                        )
                    )
            gov_prds = [
                normalize_id("PRD", item)
                for item in as_str_list(fm.get("governing_prd") or fm.get("governing_prds"))
            ]
            for prd_ref in gov_prds:
                if prd_ref not in prd_ids:
                    findings.append(
                        Finding(
                            check="specops-graph",
                            path=_rel(root, md),
                            message=f"{us_id or md.name} references unknown PRD '{prd_ref}'.",
                        )
                    )
            if not _GHERKIN_BLOCK_RE.search(text):
                findings.append(
                    Finding(
                        check="specops-graph",
                        path=_rel(root, md),
                        message=f"{us_id or md.name} is missing a ```gherkin Scenario: block.",
                    )
                )

    referenced_stories: set[str] = set()
    for bucket in ("proposed", "refined", "complete"):
        bdir = docs_proj / "backlog" / bucket
        if not bdir.is_dir():
            continue
        for md in sorted(bdir.glob("*.md")):
            fm = parse_frontmatter(md.read_text(encoding="utf-8"))
            task_id = _extract_doc_id("TASK", md, fm, _TASK_FILE_RE)
            rel_path = _rel(root, md)
            for adr_ref in [normalize_id("ADR", x) for x in as_str_list(fm.get("governing_adrs"))]:
                if adr_ref not in adr_ids:
                    findings.append(
                        Finding(
                            check="specops-graph",
                            path=rel_path,
                            message=f"{task_id or md.name} references unknown ADR '{adr_ref}'.",
                        )
                    )
            for prd_ref in [normalize_id("PRD", x) for x in as_str_list(fm.get("governing_prds"))]:
                if prd_ref not in prd_ids:
                    findings.append(
                        Finding(
                            check="specops-graph",
                            path=rel_path,
                            message=f"{task_id or md.name} references unknown PRD '{prd_ref}'.",
                        )
                    )
            for us_ref in [normalize_id("US", x) for x in as_str_list(fm.get("governing_stories"))]:
                referenced_stories.add(us_ref)
                if us_ref not in story_ids:
                    findings.append(
                        Finding(
                            check="specops-graph",
                            path=rel_path,
                            message=f"{task_id or md.name} references unknown story '{us_ref}'.",
                        )
                    )
            if bucket == "complete" and require_prs_on_complete and not as_str_list(fm.get("prs")):
                findings.append(
                    Finding(
                        check="specops-graph",
                        path=rel_path,
                        message=f"Completed {task_id or md.name} is missing prs: ['#N'] metadata.",
                    )
                )

    for orphan in sorted(story_ids - referenced_stories):
        findings.append(
            Finding(
                check="specops-graph",
                path="docs/project/user_stories/accepted",
                message=f"Orphan accepted story {orphan} has no linked backlog task.",
            )
        )
    return findings


def extract_specops_tasks(commit_messages: Sequence[str]) -> list[str]:
    """Extract and normalize unique SpecOps-Task trailers preserving first-seen order."""
    seen: set[str] = set()
    ordered: list[str] = []
    for msg in commit_messages:
        for match in _TASK_TRAILER_RE.finditer(msg):
            task_id = normalize_id("TASK", match.group(1))
            if task_id and task_id not in seen:
                seen.add(task_id)
                ordered.append(task_id)
    return ordered


_REFINED_REL = "docs/project/backlog/refined"


def _head_refined_task_ids(root: Path) -> set[str]:
    """TASK IDs with status: Refined in backlog/refined/ at HEAD (the commit's parent tree)."""
    import subprocess

    listing = subprocess.run(
        ["git", "-C", str(root), "ls-tree", "--name-only", "HEAD", f"{_REFINED_REL}/"],
        capture_output=True,
        text=True,
        check=False,
    )
    if listing.returncode != 0:
        return set()
    active: set[str] = set()
    for rel in sorted(line.strip() for line in listing.stdout.splitlines() if line.strip().endswith(".md")):
        shown = subprocess.run(
            ["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True, text=True, check=False
        )
        if shown.returncode != 0:
            continue
        fm = parse_frontmatter(shown.stdout)
        if str(fm.get("status", "")).strip().lower() == "refined":
            task_id = _extract_doc_id("TASK", Path(rel), fm, _TASK_FILE_RE)
            if task_id:
                active.add(task_id)
    return active


def collect_refined_task_ids(root: Path, *, include_head: bool = False) -> set[str]:
    """Collect normalized TASK-XXXX IDs with status: Refined in backlog/refined/.

    With ``include_head``, tasks refined at ``HEAD`` also count, so the
    integration commit that moves its own task to ``complete/`` is accepted.
    """
    refined_dir = root / "docs" / "project" / "backlog" / "refined"
    active: set[str] = _head_refined_task_ids(root) if include_head else set()
    if not refined_dir.is_dir():
        return active
    for md in sorted(refined_dir.glob("*.md")):
        fm = parse_frontmatter(md.read_text(encoding="utf-8"))
        status = str(fm.get("status", "")).strip().lower()
        if status == "refined":
            task_id = _extract_doc_id("TASK", md, fm, _TASK_FILE_RE)
            if task_id:
                active.add(task_id)
    return active


def evaluate_active_task_gate(
    root: Path,
    *,
    changed_files: Sequence[str],
    commit_messages: Sequence[str],
    include_head: bool = False,
    diff_text: str = "",
    first_party_owners: Sequence[str] = (),
) -> list[Finding]:
    """Enforce SpecOps-Task trailer pointing to an active Refined task for non-docs changes.

    With ``first_party_owners`` set, a trailer-less change whose ``diff_text``
    only moves first-party SHA pins (plus lockfiles) passes (ADR-0016).
    """
    non_docs = [
        item.strip()
        for item in changed_files
        if item.strip() and not item.strip().lstrip("./").startswith("docs/")
    ]
    if not non_docs:
        return []

    task_ids = extract_specops_tasks(commit_messages)
    if not task_ids:
        verdict = is_first_party_pin_bump(diff_text, first_party_owners)
        if first_party_owners and verdict.is_pin_bump:
            return []
        hint = f" Not a first-party pin bump: {verdict.reason}." if first_party_owners else ""
        return [
            Finding(
                check="active-task-gate",
                message=(
                    "Non-docs changes require a 'SpecOps-Task: TASK-XXXX' commit trailer "
                    f"(changed: {non_docs[0]}).{hint}"
                ),
            )
        ]

    active_refined = collect_refined_task_ids(root, include_head=include_head)
    invalid = [task_id for task_id in task_ids if task_id not in active_refined]
    if invalid:
        return [
            Finding(
                check="active-task-gate",
                message=(
                    f"SpecOps-Task trailer(s) {invalid} do not reference an active "
                    "Refined task in docs/project/backlog/refined/."
                ),
            )
        ]
    return []
