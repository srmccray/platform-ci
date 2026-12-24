---
id: '0013'
title: Worktree-safe git hook installer and polyrepo service bootstrap CLI
status: Proposed
created: 2026-12-23
target_bc: scaffold
dependencies:
  - TASK-0005
  - TASK-0008
  - TASK-0012
governing_adrs:
  - ADR-0005
  - ADR-0010
  - ADR-0011
  - ADR-0012
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0006
governing_stories:
  - US-0008
---

# TASK-0013: Worktree-safe git hook installer and polyrepo service bootstrap CLI

## Summary
Implement `uv run platform-ci hooks install [--repo <dir>] [--check]` (using `git rev-parse --git-path hooks` for `.worktrees/<task-id>` compatibility, installing `pre-commit`, `commit-msg`, `pre-push`) and `uv run platform-ci bootstrap [--dir <dir>] [--ci-sha <40-sha>] [--check] [--dry-run]` generating `.github/dependabot.yml`, thin SHA-pinned workflow callers, `AGENTS.md` custom invariants, and digest-pinned ARM64 Lambda `Dockerfile`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `platform-ci bootstrap --dir <tmp> --ci-sha <40-sha>` generates all template files and passes `platform-ci supply-chain` on `<tmp>`.
2. `platform-ci bootstrap --check` exits `0` when templates match and `1` on drift without mutating existing `src/` or `docs/project/`.
3. `platform-ci hooks install --repo <dir> [--check]` installs and verifies hooks in both standard repos and git worktrees.

## Acceptance Criteria

```gherkin
Scenario: Bootstrap and worktree-safe hooks installer generate and verify compliant files
  Given a target repository or git worktree and a 40-char platform-ci SHA
  When Dev runs `platform-ci bootstrap --dir <tmp> --ci-sha <40-sha>` and `platform-ci hooks install --repo <tmp> --check`
  Then all files are created cleanly, hooks pass --check in worktrees, and `platform-ci supply-chain` exits 0
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify bootstrap template rendering rejects non-40-char `--ci-sha` inputs and produces deterministic output idempotently.

## Mutation Testing Scope
- `src/platform_ci/scaffold/bootstrap.py`, `src/platform_ci/scaffold/hooks.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/scaffold/`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
