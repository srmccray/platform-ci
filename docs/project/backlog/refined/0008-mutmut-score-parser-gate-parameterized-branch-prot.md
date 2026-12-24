---
id: '0008'
title: Mutmut score parser gate parameterized branch protection and specops_guard CLI
status: Refined
created: 2026-12-23
target_bc: specops_guard
dependencies:
  - TASK-0001
  - TASK-0007
governing_adrs:
  - ADR-0003
  - ADR-0004
  - ADR-0006
  - ADR-0009
governing_prds:
  - PRD-0003
governing_stories:
  - US-0004
---

# TASK-0008: Mutmut score parser gate parameterized branch protection and specops_guard CLI

## Summary
Implement `mutmut` results parsing and `>= 80%` score gate (`timeout` counted as killed, `--require-mutants`, `--json`), parameterized GitHub branch protection inspection/application (`gh api`), and `platform_ci.specops_guard.cli:register_cli` exposing `specops-guard`, `mutation-gate`, and `branch-protection` subcommands. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `uv run platform-ci mutation-gate --results-file <path> --min-score 80 --require-mutants` exits `0` when `(killed + timeout) / total_scored >= 80.0` with `total_scored > 0`, and `1` otherwise.
2. `uv run platform-ci branch-protection --repo <owner/repo> --check` evaluates required status checks and `enforce_admins` via injectable `gh` runner.
3. `uv run platform-ci specops-guard --check-graph --verify-commit-msg <file> --verify-pr` exposes all graph and PR lifecycle gates.

## Acceptance Criteria

```gherkin
Scenario: Mutation gate and branch protection CLI enforce thresholds
  Given a mutmut results file and a branch protection API payload
  When Robin runs `uv run platform-ci mutation-gate --min-score 80 --require-mutants` and `uv run platform-ci branch-protection --check`
  Then both commands exit 0 when thresholds are met and exit 1 on insufficient kill score or missing required checks
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `compute_mutation_score` and `evaluate_mutation_gate` return scores in `[0.0, 100.0]` and monotonically pass/fail around `min_score` across arbitrary non-negative mutant counts.

## Mutation Testing Scope
- `src/platform_ci/specops_guard/mutation_gate.py`, `src/platform_ci/specops_guard/branch_protection.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/specops_guard/`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
