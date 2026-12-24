---
id: '0014'
title: Diataxis polyrepo migration guides CLI reference specs and cutover runbooks
status: Proposed
created: 2026-12-23
target_bc: scaffold
dependencies:
  - TASK-0010
  - TASK-0012
  - TASK-0013
governing_adrs:
  - ADR-0001
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0006
  - PRD-0007
governing_stories:
  - US-0006
  - US-0007
  - US-0008
---

# TASK-0014: Diataxis polyrepo migration guides CLI reference specs and cutover runbooks

## Summary
Author Diataxis documentation in `docs/reference/cli.md`, `docs/how-to/bootstrap-project.md`, and migration runbooks for `platform-cdk`, `identity-service`, `movie-ranking-v2`, and Project #3 covering `[tool.platform_ci.*]` configuration, `reusable-*.yml` caller templates, `platform-ci hooks`, and upstream-first 40-char SHA release bumps. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `docs/reference/cli.md` documents every `platform-ci` subcommand (`invariants`, `supply-chain`, `dependency-audit`, `specops-guard`, `mutation-gate`, `branch-protection`, `aws-preflight`, `smoke-check`, `lambda-smoke`, `build-docs`, `hooks`, `bootstrap`).
2. `docs/how-to/bootstrap-project.md` documents Project #3 bootstrap and `identity-service` / `movie-ranking-v2` / `platform-cdk` cutover steps.
3. `uv run spec-ops docs build` and `uv run platform-ci build-docs` exit `0` with zero broken Markdown links.

## Acceptance Criteria

```gherkin
Scenario: Diataxis documentation builds cleanly with complete CLI and migration coverage
  Given updated CLI reference, bootstrap how-to, and polyrepo migration docs
  When Dev runs `uv run spec-ops docs build` and `uv run platform-ci build-docs --out site`
  Then both commands exit 0 with zero broken relative Markdown links
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify documentation link-checking and Diataxis section-classification helpers handle arbitrary valid Markdown paths.

## Mutation Testing Scope
- Documentation link-integrity and `docs build` smoke tests in `tests/`.

## Definition of Done
1. `uv run spec-ops docs build`, `uv run spec-ops health`, and `uv run pytest` pass cleanly.
2. Zero broken links across `docs/`.
3. All PRD-0001..PRD-0007 outcomes and Diataxis guides are synchronized.
