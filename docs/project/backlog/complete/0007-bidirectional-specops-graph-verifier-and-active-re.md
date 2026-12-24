---
id: '0007'
title: Bidirectional SpecOps graph verifier and active Refined SpecOps-Task gate
status: Complete
prs:
  - "#7"
governing_adrs:
- ADR-0001
- ADR-0003
- ADR-0005
- ADR-0006
- ADR-0009
- ADR-0015
governing_prds:
- PRD-0003
governing_stories:
- US-0004
target_bc: specops_guard
---

# TASK-0007: Bidirectional SpecOps graph verifier and active Refined SpecOps-Task gate

## Summary
Implement pure domain PMaC frontmatter parsing, bidirectional Persona -> PRD -> User Story (` ```gherkin Scenario:`) -> Backlog Task (`prs: ['#N']` on `complete/`) -> ADR graph verification, and `SpecOps-Task: TASK-XXXX` active `Refined` task commit/PR enforcement in `src/platform_ci/specops_guard/`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `check_specops_graph()` detects orphan stories, missing Gherkin scenarios, unregistered personas, unknown ADRs/PRDs, and `complete/` tasks lacking `prs: ['#N']`.
2. `extract_specops_tasks()` normalizes `SpecOps-Task:` trailers across varied casing and digit padding.
3. `evaluate_active_task_gate()` allows `docs/`-only changes and rejects non-`docs/` changes lacking a `SpecOps-Task:` trailer pointing to a `Refined` task.

## Acceptance Criteria

```gherkin
Scenario: SpecOps graph and active-task gate validate bidirectional links and commit trailers
  Given a repository with complete PMaC links and non-docs changes
  When Robin runs check_specops_graph and evaluate_active_task_gate
  Then docs-only changes or Refined SpecOps-Task trailers pass while missing or non-Refined task trailers fail
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `parse_frontmatter`, `_norm_id`, and `extract_specops_tasks` handle arbitrary valid YAML frontmatter and task ID formats idempotently.

## Mutation Testing Scope
- `src/platform_ci/specops_guard/graph_and_gate.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox unit, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/specops_guard/graph_and_gate.py`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
