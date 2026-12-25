---
id: '0030'
title: "Document release-driving commit messages and automated pin bumps for agents"
status: Refined
created: 2026-12-24
target_bc: release
dependencies:
  - TASK-0029
governing_adrs:
  - ADR-0016
governing_prds:
  - PRD-0008
governing_stories:
  - US-0011
---

# TASK-0030: Document release-driving commit messages and automated pin bumps for agents

## Summary
ADR-0016 (platform-ci ADR-0016) made commit subjects decide releases for this provider and automated first-party pin bumps, but `AGENTS.md` still told agents to hand-bump SHAs and to keep every update human-reviewed. `spec-ops worktree finish` also defaults to a `feat(task-XXXX):` subject, which is a minor release, so an unmarked breaking change would auto-merge into consumers.

Update the `AGENTS.md` custom invariants:
- **Release-driving commit messages**: bump table, mandatory `!`/`BREAKING CHANGE:` for consumer-breaking changes, `worktree finish` and PR-title subjects, and `release next-version` as a pre-merge check.
- Reword the existing pinning/upstream-first invariants so they no longer contradict ADR-0016.

## Acceptance Criteria
```gherkin
Scenario: Agents read how commit messages and pin bumps behave
  Given an agent opens AGENTS.md in this repository
  When it prepares a commit or reviews a srmccray/* pin change
  Then the custom invariants state the bump each commit type produces, require "!" or "BREAKING CHANGE:" for consumer-breaking changes, and describe platform-pins/<provider> PRs and the bump-pins workflow
```

## Property Invariants
- None. Documentation only.

## Mutation Testing Scope
- None.

## Definition of Done
1. `uv run platform-ci invariants --all`, `uv run platform-ci specops-guard --check-graph` and `uv run spec-ops health` pass, with `AGENTS.md` custom invariants inside the `BEGIN/END CUSTOM INVARIANTS` markers.
