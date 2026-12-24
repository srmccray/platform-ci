---
id: '0022'
title: "Clear inherited GIT_DIR and related variables in generated git hooks"
status: Proposed
created: 2026-12-24
target_bc: scaffold
dependencies:
  - TASK-0021
governing_adrs:
  - ADR-0005
governing_prds:
  - PRD-0006
governing_stories:
  - US-0004
  - US-0008
---

# TASK-0022: Clear inherited GIT_DIR and related variables in generated git hooks

## Summary
Git runs hooks with `GIT_DIR` (and sometimes `GIT_INDEX_FILE` / `GIT_WORK_TREE`) set, and `render_pre_push` in `src/platform_ci/scaffold/hooks.py` passes them on to every configured `[tool.platform_ci.hooks] pre_push` command. Any command in that list that creates its own temporary repositories, for example a consumer test suite run with `uv run pytest`, then acts on the consumer's real repository.

On 2026-12-24, identity-service's hook tests, run from a `spec-ops` worktree pre-push hook, set `core.bare=true` and test `user.*` values in the real `.git/config` (identity TASK-0080). Clearing these variables in the generated hooks protects every consumer that pushes from worktrees.

## Problem Statement & Context
- The hook already runs from the work tree root, so commands that need git can find the repository from the working directory. Clearing the variables loses nothing for normal commands.
- Scope: the generated `pre-push`, `pre-commit` and `commit-msg` scripts unset these variables after `set -eu`. Commands that read `GIT_DIR` on purpose still work through repository discovery. Consumers pick up the change by re-running `platform-ci hooks install`, which `hooks --check` reports as drift.

## Acceptance Criteria (draft, refine before scheduling)
```gherkin
Scenario: Pre-push commands cannot reach the host repository through inherited GIT_DIR
  Given a consumer repository with platform-ci hooks installed and a pre_push command that runs git init and git -C <tmp> config in a temp directory
  When the developer pushes from a linked worktree
  Then the pre_push command operates only on its temp repository
  And the consumer's .git/config and branch list are unchanged
```

## Definition of Done (Blackbox Frontdoor TDD)
1. A blackbox test installs the hooks in a temp consumer with a linked worktree, pushes to a local bare remote, and checks that the consumer's config is unchanged.
2. `platform-ci hooks --check` reports drift on hooks installed before this change, and `platform-ci hooks install` fixes it.
3. A tagged SHA is published, and consumer pins are bumped separately.
