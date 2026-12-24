---
id: '0022'
title: "Clear inherited GIT_DIR and related variables in generated git hooks"
status: Refined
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
- Scope: the generated hooks unset `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR`, `GIT_INDEX_FILE`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES` and `GIT_PREFIX` before they run any non-git command. Commands that need git find the repository by discovery from the work-tree root.
  - `pre-push`: unset everything right after `set -eu`, before the configured commands.
  - `pre-commit`: read the branch and the staged file lists with git first, while `GIT_INDEX_FILE` still points at the index being committed (`git commit -a` and `git commit <path>` use a temporary index). Then unset everything and run `uv lock --check`, `bash -n` and the `platform-ci` gates from those captured lists.
  - `commit-msg`: unset everything *except* `GIT_INDEX_FILE`, because `specops-guard --verify-commit-msg` reads `git diff --cached` and must see the temporary index of `git commit -a`. The hook runs no consumer-configured commands, so keeping the index path leaks nothing to other repositories. Consumers pick up the change by re-running `platform-ci hooks install`, which `hooks --check` reports as drift.

## Acceptance Criteria
```gherkin
Scenario: Pre-push commands cannot reach the host repository through inherited GIT_DIR
  Given a consumer repository with platform-ci hooks installed and a pre_push command that runs git init and git -C <tmp> config in a temp directory
  When the developer pushes from a linked worktree
  Then the pre_push command operates only on its temp repository
  And the consumer's .git/config and branch list are unchanged

Scenario: commit-msg still sees the index of git commit -a after clearing variables
  Given a consumer repository with platform-ci hooks installed and a Refined task at HEAD
  When the developer runs git commit -a on a non-docs change without a SpecOps-Task trailer
  Then the commit is rejected by the commit-msg gate
```

## Property Invariants
- In every rendered hook, the `unset` line comes after `set -eu`, and no line after it runs `git` (pre-push and pre-commit).
- For any configured `pre_push` list, the rendered hook is the shebang, `set -eu`, the unset line, then each command once, in order.
- `render_hook_templates(DEFAULT_PRE_PUSH_COMMANDS) == HOOK_TEMPLATES` still holds.

## Mutation Testing Scope
- `src/platform_ci/scaffold/hooks.py` (template rendering)

## Definition of Done (Blackbox Frontdoor TDD)
1. A blackbox test installs the hooks in a temp consumer with a linked worktree, pushes to a local bare remote, and checks that the consumer's config is unchanged.
2. `platform-ci hooks --check` reports drift on hooks installed before this change, and `platform-ci hooks install` fixes it.
3. A tagged SHA is published, and consumer pins are bumped separately.
