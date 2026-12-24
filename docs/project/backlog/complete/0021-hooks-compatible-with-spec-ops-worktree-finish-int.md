---
id: '0021'
title: Hooks compatible with spec-ops worktree finish integration commits and configurable
  pre-push
status: Complete
prs:
  - "commit:02ad7a2"
dependencies:
- TASK-0020
governing_adrs:
- ADR-0005
governing_prds:
- PRD-0006
governing_stories:
- US-0004
- US-0008
target_bc: scaffold
---

# TASK-0021: Hooks compatible with spec-ops worktree finish integration commits and configurable pre-push

## Summary
Consumer found it: platform-cdk TASK-0017. `platform-ci hooks install` cannot be adopted in repos that integrate through `spec-ops worktree finish`, or in TypeScript repos:

1. **commit-msg rejects integration commits.** `specops-guard --verify-commit-msg` requires the trailer's task to be in `backlog/refined/` in the *working tree*. An integration (squash) commit moves that task to `complete/` in the same commit, so the gate rejects exactly the commit that completes the task. Fix: `collect_refined_task_ids(root, include_head=True)` also accepts tasks whose file is in `backlog/refined/` with `status: Refined` at `HEAD`, which is the commit's parent tree. Only the commit-msg path opts in; `--verify-pr` and `--check-graph` are unchanged.
2. **pre-push is Python-only.** It hard-codes `uv run ruff check src tests`, `uv run mypy src` and `uv run pytest`. Fix: `[tool.platform_ci.hooks] pre_push = ["cmd", ...]` in `pyproject.toml`, rendered into the hook at `hooks install` (and compared by `hooks install --check`). The default keeps today's commands, so existing consumers see no drift.

## Checkable Outcomes
1. A commit whose `SpecOps-Task` names a task moved refined→complete in that same commit passes `--verify-commit-msg`; a task that was never refined, or one already complete at `HEAD`, still fails.
2. `hooks install` writes the configured pre-push commands; `hooks install --check` reports drift when the config changes; repos without `[tool.platform_ci.hooks]` get byte-identical hooks to the previous release.
3. platform-cdk pins the new SHA and installs the hooks, with `pre_push = ["uv lock --check", "npm test", "uv run pytest"]`.

## Acceptance Criteria

```gherkin
Scenario: commit-msg gate accepts the integration commit that completes its task
  Given a repository whose HEAD has TASK-0001 in backlog/refined/ with status Refined
  And a staged change that moves TASK-0001 to backlog/complete/ with a non-docs file
  When a commit message with "SpecOps-Task: TASK-0001" is verified with --verify-commit-msg
  Then specops-guard passes, and the same message naming a task absent from refined/ at HEAD fails

Scenario: pre-push hook commands are configurable per repository
  Given pyproject.toml with [tool.platform_ci.hooks] pre_push = ["npm test"]
  When Dev runs `platform-ci hooks install`
  Then the pre-push hook runs exactly the configured commands and `hooks install --check` passes
```

## Property Invariants
- Accepted task IDs equal the union of the working-tree and `HEAD` refined sets, and `include_head=False` keeps the old behavior exactly.
- The rendered pre-push hook contains each configured command once, in order, after `set -eu`; the default config renders the previous template byte-for-byte.

## Mutation Testing Scope
- `src/platform_ci/specops_guard/graph_and_gate.py` (`collect_refined_task_ids`)
- `src/platform_ci/scaffold/hooks.py` (template rendering)

## Definition of Done
1. Blackbox tests via the `platform-ci` CLI frontdoor plus property tests pass (`uv run pytest`); mutation score on the listed scope is at least the repo threshold.
2. `uv run platform-ci invariants --all`, `supply-chain`, `specops-guard --check-graph`, `uv run spec-ops health`, and `uv lock --check` pass.
3. The release SHA is recorded for consumers; platform-cdk TASK-0017 pins it.
