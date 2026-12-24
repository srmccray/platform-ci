"""Blackbox, BDD, and Hypothesis tests for platform_ci.specops_guard.graph_and_gate."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.core import Finding
from platform_ci.specops_guard import (
    check_specops_graph,
    collect_adr_ids,
    evaluate_active_task_gate,
    extract_specops_tasks,
    load_personas,
)


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _seed_valid_repo(root: Path) -> None:
    _write(
        root / "docs/project/user_stories/PERSONAS.md",
        "# Personas\n\n## 1. Robin — Reviewer\n- Role: Auditor\n",
    )
    _write(
        root / "docs/project/adrs/accepted/adr-0001-spec.md",
        "# ADR-0001: Spec\n\n## Status\nAccepted\n",
    )
    _write(
        root / "docs/project/product/accepted/prd-0001-guard.md",
        "---\nid: '0001'\nstatus: Accepted\ntarget_persona: Robin\n---\n"
        "- [US-0001](../../user_stories/accepted/us-0001-guard.md)\n"
        "- [TASK-0001](../../backlog/refined/0001-guard.md)\n",
    )
    _write(
        root / "docs/project/user_stories/accepted/us-0001-guard.md",
        "---\nid: '0001'\nstatus: Accepted\npersona: Robin\ngoverning_prd: PRD-0001\n---\n"
        "```gherkin\nScenario: Guard\n  Given a repo\n  When run\n  Then pass\n```\n",
    )
    _write(
        root / "docs/project/backlog/refined/0001-guard.md",
        "---\nid: '0001'\ntitle: Guard\nstatus: Refined\n"
        "governing_adrs:\n  - ADR-0001\n"
        "governing_prds:\n  - PRD-0001\n"
        "governing_stories:\n  - US-0001\n---\n",
    )


@scenario(
    "features/specops_graph.feature",
    "SpecOps graph and active-task gate validate bidirectional links and commit trailers",
)
def test_specops_graph_and_gate_bdd() -> None:
    """Execute BDD scenario for graph verifier and active-task gate."""


@bdd_given("a repository with complete PMaC links and non-docs changes", target_fixture="ctx")
def given_complete_repo(tmp_path: Path) -> dict[str, object]:
    _seed_valid_repo(tmp_path)
    return {"root": tmp_path}


@when("Robin runs check_specops_graph and evaluate_active_task_gate")
def when_run_graph_and_gate(ctx: dict[str, object]) -> None:
    root = ctx["root"]
    assert isinstance(root, Path)
    ctx["graph"] = check_specops_graph(root)
    ctx["docs_only"] = evaluate_active_task_gate(
        root, changed_files=["./docs/index.md", "  "], commit_messages=["docs: update"]
    )
    ctx["refined_pr"] = evaluate_active_task_gate(
        root,
        changed_files=["src/app.py"],
        commit_messages=["feat: add\n\nSpecOps-Task: TASK-0001"],
    )
    ctx["missing_trailer"] = evaluate_active_task_gate(
        root, changed_files=["src/app.py"], commit_messages=["feat: no trailer"]
    )
    ctx["non_refined"] = evaluate_active_task_gate(
        root,
        changed_files=["src/app.py"],
        commit_messages=["feat: wrong\n\nSpecOps-Task: TASK-9999"],
    )


@then(
    "docs-only changes or Refined SpecOps-Task trailers pass while missing or non-Refined task trailers fail"
)
def then_verify_outcomes(ctx: dict[str, object]) -> None:
    assert ctx["graph"] == []
    assert ctx["docs_only"] == []
    assert ctx["refined_pr"] == []
    assert ctx["missing_trailer"] == [
        Finding(
            check="active-task-gate",
            message=(
                "Non-docs changes require a 'SpecOps-Task: TASK-XXXX' commit trailer "
                "(changed: src/app.py)."
            ),
        )
    ]
    assert ctx["non_refined"] == [
        Finding(
            check="active-task-gate",
            message=(
                "SpecOps-Task trailer(s) ['TASK-9999'] do not reference an active "
                "Refined task in docs/project/backlog/refined/."
            ),
        )
    ]


def test_load_personas_and_collect_adr_ids_variants(tmp_path: Path) -> None:
    assert load_personas(tmp_path / "docs/project") == set()
    assert collect_adr_ids(tmp_path / "docs/project") == set()
    _write(
        tmp_path / "docs/project/user_stories/PERSONAS.md",
        "## Dev — Developer\n## 2. Ops - Operator\n",
    )
    assert load_personas(tmp_path / "docs/project") == {"Dev", "Ops"}

    _write(tmp_path / "docs/project/adrs/accepted/REGISTRY.MD", "# Registry\n")
    _write(
        tmp_path / "docs/project/adrs/accepted/custom-adr.md",
        "---\nid: '7'\n---\n# Custom\n",
    )
    _write(tmp_path / "docs/project/adrs/accepted/adr-0002-two.md", "# Two\n")
    _write(tmp_path / "docs/project/adrs/accepted/heading.md", "# ADR-3: Heading\n")
    assert collect_adr_ids(tmp_path / "docs/project") == {"ADR-0007", "ADR-0002", "ADR-0003"}


def test_graph_detects_all_broken_links_and_missing_prs(tmp_path: Path) -> None:
    _seed_valid_repo(tmp_path)
    _write(
        tmp_path / "docs/project/product/shipped/prd-0002-bad.md",
        "---\ntarget_persona: Unknown\n---\nNo links\n",
    )
    _write(
        tmp_path / "docs/project/user_stories/accepted/us-0002-orphan.md",
        "---\npersona: Ghost\ngoverning_prd: PRD-0099\n---\nNo gherkin here\n",
    )
    _write(
        tmp_path / "docs/project/backlog/complete/0002-done.md",
        "---\nstatus: Complete\n"
        "governing_adrs: [ADR-0099]\n"
        "governing_prds: [PRD-0099]\n"
        "governing_stories: [US-0099]\n---\n",
    )
    findings = check_specops_graph(tmp_path)
    expected = [
        Finding(
            check="specops-graph",
            path="docs/project/product/shipped/prd-0002-bad.md",
            message="PRD-0002 references unregistered persona 'Unknown'.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/product/shipped/prd-0002-bad.md",
            message="PRD-0002 has no linked user story (us-).",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/product/shipped/prd-0002-bad.md",
            message="PRD-0002 has no linked backlog task (/backlog/).",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/user_stories/accepted/us-0002-orphan.md",
            message="US-0002 references unregistered persona 'Ghost'.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/user_stories/accepted/us-0002-orphan.md",
            message="US-0002 references unknown PRD 'PRD-0099'.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/user_stories/accepted/us-0002-orphan.md",
            message="US-0002 is missing a ```gherkin Scenario: block.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/backlog/complete/0002-done.md",
            message="TASK-0002 references unknown ADR 'ADR-0099'.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/backlog/complete/0002-done.md",
            message="TASK-0002 references unknown PRD 'PRD-0099'.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/backlog/complete/0002-done.md",
            message="TASK-0002 references unknown story 'US-0099'.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/backlog/complete/0002-done.md",
            message="Completed TASK-0002 is missing prs: ['#N'] metadata.",
        ),
        Finding(
            check="specops-graph",
            path="docs/project/user_stories/accepted",
            message="Orphan accepted story US-0002 has no linked backlog task.",
        ),
    ]
    assert findings == expected
    no_prs = check_specops_graph(tmp_path, require_prs_on_complete=False)
    assert len(no_prs) == len(expected) - 1


def test_missing_personas_and_active_task_gate_non_refined_status(tmp_path: Path) -> None:
    findings = check_specops_graph(tmp_path)
    assert findings == [
        Finding(
            check="specops-graph",
            path="docs/project/user_stories/PERSONAS.md",
            message="PERSONAS.md missing or defines no personas.",
        )
    ]
    _write(
        tmp_path / "docs/project/backlog/refined/0005-draft.md",
        "---\nid: '0005'\nstatus: Proposed\n---\n",
    )
    gate = evaluate_active_task_gate(
        tmp_path,
        changed_files=["src/x.py"],
        commit_messages=["SpecOps-Task: TASK-0005"],
    )
    assert len(gate) == 1
    assert gate[0].check == "active-task-gate"


def test_dogfood_platform_ci_graph_clean() -> None:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    assert check_specops_graph(repo_root) == []


@settings(max_examples=25)
@given(
    num=st.integers(min_value=1, max_value=999),
    prefix=st.sampled_from(["TASK-", "task-", ""]),
)
def test_extract_specops_tasks_normalizes_and_dedups(num: int, prefix: str) -> None:
    raw = f"{prefix}{num}"
    msgs = [
        f"feat: one\n\nSpecOps-Task: {raw}",
        f"fix: two\n\nspecops-task: TASK-{str(num).zfill(4)}",
    ]
    assert extract_specops_tasks(msgs) == [f"TASK-{str(num).zfill(4)}"]
