---
id: '0025'
title: "Let spec-ops worktree finish integration commits pass the pre-commit graph check"
status: Refined
created: 2026-12-24
target_bc: scaffold
allows_dependencies: true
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

### Design Decision (Option a)
`HOOK_TEMPLATES["pre-commit"]` runs `uv run platform-ci specops-guard --check-graph --no-require-prs`. Bidirectional PMaC links (Personas, PRDs, User Stories, Gherkin scenarios, Task governing links, and zero orphan stories) remain enforced at `pre-commit` time, while `prs:` frontmatter enforcement on `complete/` tasks is deferred to CI (`uv run platform-ci specops-guard --check-graph`), where a PR number or squash commit SHA exists. `commit-msg` continues enforcing `SpecOps-Task:` trailers against working-tree + `HEAD` `Refined` tasks (`TASK-0021`).

## Acceptance Criteria
```gherkin
Scenario: spec-ops worktree finish integrates with current managed hooks
  Given a consumer with platform-ci hooks installed and require_prs_on_complete = true
  When Dev runs uv run spec-ops worktree finish --task-id TASK-XXXX
  Then the squash commit on main passes pre-commit and commit-msg
  And specops-guard --check-graph in CI still requires prs metadata on complete tasks
```

## Property Invariants
- For any list of completed tasks with or without `prs:` metadata, `check_specops_graph(repo, require_prs_on_complete=False)` returns `[]` while `check_specops_graph(repo, require_prs_on_complete=True)` returns one finding per `prs`-less completed task.
- For any configured `pre_push` command sequence, `render_hook_templates(cmds)["pre-commit"]` ends with `uv run platform-ci specops-guard --check-graph --no-require-prs`.

## Mutation Testing Scope
- `src/platform_ci/scaffold/hooks.py`
- `src/platform_ci/specops_guard/graph_and_gate.py`

## Definition of Done (Blackbox Frontdoor TDD)
1. CLI frontdoor, BDD, and Hypothesis property tests pass (`uv run pytest`); `ruff`, `mypy`, `invariants --all`, `supply-chain`, and `specops-guard --check-graph` pass.
2. Scoped `mutmut` on `src/platform_ci/scaffold/hooks.py` achieves `>= 80%` kill score under `platform-ci mutation-gate`.
3. `uv run spec-ops worktree finish --task-id TASK-0025` integrates cleanly onto `main` using the updated `pre-commit` hook.
