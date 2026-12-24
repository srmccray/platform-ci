---
id: '0003'
title: PMaC IDs registries PRIORITY sync links CSS tokens secrets and invariants CLI
status: Refined
created: 2026-12-23
target_bc: invariants
dependencies:
  - TASK-0001
  - TASK-0002
governing_adrs:
  - ADR-0001
  - ADR-0003
  - ADR-0005
  - ADR-0006
  - ADR-0009
  - ADR-0012
governing_prds:
  - PRD-0001
governing_stories:
  - US-0001
---

# TASK-0003: PMaC IDs registries PRIORITY sync links CSS tokens secrets and invariants CLI

## Summary
Implement PMaC ID uniqueness, `REGISTRY.md` & `PRIORITY.md` synchronization, relative Markdown link integrity, optional CSS custom-property `var(--token)` validation (`css_styles_dir`), secret regex scanning (`PRIVATE KEY`, `AKIA...`, `ghp_...`), and `platform_ci.invariants.cli:register_cli` exposing `uv run platform-ci invariants [--all] [--json]`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `uv run platform-ci invariants --all` exits `0` on compliant repos and `1` with file-path and line diagnostics for duplicate IDs, missing `REGISTRY.md`/`PRIORITY.md` entries, broken Markdown links, undefined CSS `var(--token)`, or secret matches.
2. `[tool.platform_ci.invariants]` overrides `source_roots`, `grandfathered`, `bc_names`, `allowed_bc_deps`, `css_styles_dir`, and `extra_domain_modules`.
3. `platform_ci.invariants.cli:register_cli` integrates cleanly with `platform-ci` CLI frontdoor.

## Acceptance Criteria

```gherkin
Scenario: Unified invariants CLI enforces PMaC, link, CSS, and secret rules
  Given a repository with broken Markdown links, undefined CSS var(--token), unindexed PRIORITY.md tasks, or leaked secret patterns
  When Robin runs `uv run platform-ci invariants --all`
  Then the CLI exits 1 reporting every violation and exits 0 once all issues are resolved
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify secret regex scanner and relative Markdown link resolver handle arbitrary valid/invalid tokens and path segments without false positives inside fenced code blocks.

## Mutation Testing Scope
- `src/platform_ci/invariants/pmac_and_security.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/invariants/`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
