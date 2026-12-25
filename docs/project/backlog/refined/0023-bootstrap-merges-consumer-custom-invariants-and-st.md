---
id: '0023'
title: "bootstrap merges consumer CUSTOM INVARIANTS and stops scaffolding scripts/hooks copies"
status: Refined
created: 2026-12-24
target_bc: scaffold
allows_dependencies: true
dependencies:
  - TASK-0022
  - TASK-0025
governing_adrs:
  - ADR-0015
governing_prds:
  - PRD-0006
governing_stories:
  - US-0008
---

# TASK-0023: bootstrap merges consumer CUSTOM INVARIANTS and stops scaffolding scripts/hooks copies

## Summary
Found by movie-ranking-v2 TASK-0117. Running `platform-ci bootstrap` (without `--check`/`--dry-run`) against a migrated consumer is destructive in two ways:

1. **`AGENTS.md` custom block is replaced, not merged.** `_expected_agents_md` swaps everything between `<!-- BEGIN CUSTOM INVARIANTS -->` and `<!-- END CUSTOM INVARIANTS -->` for platform-ci's generic three-line block, and it does so even without `--force` (`AGENTS.md` is exempt from the drift guard). movie-ranking-v2 keeps its own invariants 4–9 in that block (small-PR discipline, locked versions, worktree telemetry, single-commit batching, upstream-first shared platform, never-bootstrap). They would be silently deleted. The generic lines also cite bare `ADR-0013/0014/0015`, which collide with consumer ADR numbers.
2. **`scripts/hooks/*` is still scaffolded.** Consumers get hooks from `platform-ci hooks install` (ADR-0027 in movie-ranking-v2 retired `scripts/hooks/*`). `bootstrap --check` reports the missing copies as drift, and a forced bootstrap re-creates dead files that diverge from the installed hooks.

## Problem Statement & Context
- Append the `platform-ci` invariants inside `<!-- BEGIN CUSTOM INVARIANTS -->` ... `<!-- END CUSTOM INVARIANTS -->` using `<!-- platform-ci:begin -->` / `<!-- platform-ci:end -->` markers, keep consumer lines intact, upgrade legacy bare `ADR-0013/0014/0015` lines in place, and qualify the cited IDs as `platform-ci ADR-0013/0014/0015`.
- Drop `scripts/hooks/*` from `_render_templates` in `src/platform_ci/scaffold/bootstrap.py` and update Diataxis documentation.

## Acceptance Criteria
```gherkin
Scenario: bootstrap preserves consumer custom invariants
  Given a consumer AGENTS.md whose CUSTOM INVARIANTS block holds consumer rules 4 through 9
  When Dev runs platform-ci bootstrap without --force
  Then every consumer rule is still present and the platform-ci rules appear once, repo-qualified
  And a second run reports no AGENTS.md drift

Scenario: bootstrap no longer scaffolds hook script copies
  Given a consumer that installs hooks with platform-ci hooks install
  When Dev runs platform-ci bootstrap --check
  Then scripts/hooks/* is not reported as drift
```

## Property Invariants
- Idempotence: `_expected_agents_md(_expected_agents_md(text)) == _expected_agents_md(text)` for any string or `None`.
- Preservation: for any list of consumer rules inside `CUSTOM INVARIANTS`, running `bootstrap_repository` twice preserves every consumer rule in order, includes `platform-ci ADR-0013/0014/0015` once, and writes nothing on the second run.

## Mutation Testing Scope
- `src/platform_ci/scaffold/bootstrap.py`

## Definition of Done (Blackbox Frontdoor TDD)
1. CLI frontdoor, BDD, and Hypothesis property tests pass (`uv run pytest`); `ruff`, `mypy`, `invariants --all`, `supply-chain`, and `specops-guard --check-graph` pass.
2. Scoped `mutmut` on `src/platform_ci/scaffold/bootstrap.py` achieves `>= 80%` kill score under `platform-ci mutation-gate`.
3. Diataxis docs (`cli.md`, `bootstrap-project.md`, `migrate-existing-polyrepo-service.md`, `us-0008`) reflect the updated `bootstrap` contract.
