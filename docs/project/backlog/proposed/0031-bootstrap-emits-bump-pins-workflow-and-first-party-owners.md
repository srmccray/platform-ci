---
id: '0031'
title: "Bootstrap emits bump-pins.yml and first_party_owners for new services"
status: Proposed
created: 2026-12-24
target_bc: scaffold
dependencies:
  - TASK-0029
governing_adrs:
  - ADR-0016
governing_prds:
  - PRD-0008
governing_stories:
  - US-0011
---

# TASK-0031: Bootstrap emits bump-pins.yml and first_party_owners for new services

## Summary
Found while rolling out ADR-0016. `platform-ci bootstrap` still generates `.github/dependabot.yml` and the thin workflow callers, but not `.github/workflows/bump-pins.yml` or `[tool.platform_ci.specops_guard] first_party_owners`, and its AGENTS.md custom-invariant template doesn't mention automated pin bumps. A new service would miss first-party releases until someone wires them in by hand, as TASK-0020 (platform-cdk), TASK-0087 (identity-service), TASK-0132 (movie-ranking-v2) and TASK-0046 (local-weather) did.

Proposed: render `bump-pins.yml` pinned to `--ci-sha` (with its `# vX.Y.Z` tag when known), print the `first_party_owners` snippet, add the pin-bump invariant to the merged AGENTS.md block, and have `bootstrap --check` report a missing caller.

## Acceptance Criteria (draft, refine before scheduling)
```gherkin
Scenario: A new service receives first-party releases from day one
  Given an empty repository
  When Dev runs `uv run platform-ci bootstrap --dir . --ci-sha <sha>`
  Then .github/workflows/bump-pins.yml calls reusable-bump-pins.yml at that SHA and `bootstrap --check` passes
```
