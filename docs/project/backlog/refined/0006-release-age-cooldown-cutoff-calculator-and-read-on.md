---
id: '0006'
title: Release-age cooldown cutoff calculator and read-only dependency-audit CLI
status: Refined
created: 2026-12-23
target_bc: supply_chain
dependencies:
  - TASK-0001
  - TASK-0005
governing_adrs:
  - ADR-0004
  - ADR-0006
  - ADR-0009
  - ADR-0010
  - ADR-0011
  - ADR-0014
governing_prds:
  - PRD-0002
governing_stories:
  - US-0003
---

# TASK-0006: Release-age cooldown cutoff calculator and read-only dependency-audit CLI

## Summary
Implement `compute_cooldown_cutoff()`, `format_refresh_commands()`, and `uv run platform-ci dependency-audit --cooldown-days 7 [--allow-emergency-cve] [--run-audits] [--json]` computing the UTC `cutoff_iso` timestamp (`now - N days`), rejecting `< 7` days without `--allow-emergency-cve`, and running read-only supply-chain + configured `node_dirs` `npm audit` checks without mutating lockfiles. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `uv run platform-ci dependency-audit --cooldown-days 7 --json` outputs valid JSON with `cutoff_iso` set to `now - 7 days` in UTC and `uv lock --upgrade --exclude-newer` commands.
2. Passing `--cooldown-days < 7` without `--allow-emergency-cve` exits `1`.
3. `--run-audits` executes read-only `supply-chain` and per-`node_dir` `npm audit --audit-level=high` checks without modifying `uv.lock` or `package-lock.json`.

## Acceptance Criteria

```gherkin
Scenario: Dependency audit computes 7-day UTC cooldown cutoff and enforces minimum cooldown
  Given a repository with uv.lock and configured node_dirs
  When Robin runs `uv run platform-ci dependency-audit --cooldown-days 7 --json`
  Then the CLI exits 0 with UTC cutoff_iso and exits 1 if --cooldown-days 3 is passed without --allow-emergency-cve
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `compute_cooldown_cutoff` always returns a UTC-aware `datetime` equal to `reference - timedelta(days=cooldown_days)` and rejects `cooldown_days < 7` when `allow_emergency_cve=False`.

## Mutation Testing Scope
- `src/platform_ci/supply_chain/cooldown_audit.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/supply_chain/cooldown_audit.py`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
