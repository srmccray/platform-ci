---
id: '0025'
title: "Let spec-ops worktree finish integration commits pass the pre-commit graph check"
status: Proposed
created: 2026-12-24
target_bc: scaffold
dependencies:
  - TASK-0021
  - TASK-0022
governing_adrs:
  - ADR-0005
governing_prds:
  - PRD-0006
governing_stories:
  - US-0008
---

# TASK-0025: Let spec-ops worktree finish integration commits pass the pre-commit graph check

## Summary
Found while integrating TASK-0024. TASK-0021 made the `commit-msg` gate accept the `spec-ops worktree finish` squash commit, but the managed `pre-commit` hook still runs `specops-guard --check-graph`. With `require_prs_on_complete` (the default) that check rejects the same commit, because `finish` moves the task to `complete/` without `prs:` metadata and the commit can't cite its own SHA. TASK-0022 slipped through only because this repository's installed hooks were stale at the time. With current hooks, `finish` fails here, and every consumer that keeps `require_prs_on_complete = true` hits the same failure.

Options:
- (a) `pre-commit` runs `--check-graph --no-require-prs`, leaving the `prs:` requirement to `--verify-pr` and CI, where a PR number exists.
- (b) `--check-graph` accepts a task completed in the staged diff whose trailer matches the commit message (mirrors TASK-0021).
- (c) spec-ops `finish` writes `prs: ["branch:feat/TASK-XXXX"]` when completing a task.

TASK-0024 was integrated by a manual squash with `prs: ["commit:<branch sha>"]`.

## Acceptance Criteria (draft, refine before scheduling)
```gherkin
Scenario: spec-ops worktree finish integrates with current managed hooks
  Given a consumer with platform-ci hooks installed and require_prs_on_complete = true
  When Dev runs uv run spec-ops worktree finish --task-id TASK-XXXX
  Then the squash commit on main passes pre-commit and commit-msg
  And specops-guard --check-graph in CI still requires prs metadata on complete tasks
```
