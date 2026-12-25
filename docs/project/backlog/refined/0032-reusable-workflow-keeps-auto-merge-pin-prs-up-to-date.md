---
id: '0032'
title: "Reusable workflow keeps auto-merge pin PRs up to date with main"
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

# TASK-0032: Reusable workflow keeps auto-merge pin PRs up to date with main

## Summary
Consumers protect `main` with strict status checks ("require branches to be up to date"). When `main` moves after `reusable-bump-pins.yml` opens a `platform-pins/<provider>` PR, GitHub auto-merge stalls on `BEHIND` until someone clicks **Update branch**. That happened to identity-service #70. GitHub's merge queue would solve it, but it isn't available to repositories owned by personal accounts.

Add `reusable-update-pin-prs.yml`, which consumers call on `push` to their base branch:
- Inputs: `base-branch` (`main`) and `head-prefix` (`platform-pins/`). Secrets: `client-id`, `private-key`.
- Mints a GitHub App token (contents, pull requests and workflows write). A `GITHUB_TOKEN` push would not re-run the required checks, and merging a base that changed workflows needs `workflows` write.
- Lists open same-repository PRs into `base-branch` whose head starts with `head-prefix` and that have auto-merge enabled. Majors, which wait for review, are left alone. Each listed PR gets `PUT /pulls/{n}/update-branch`.
- A PR that is already up to date or conflicts is reported as a notice. The job never fails on it; conflicts are fixed by re-running **Bump first-party pins**.
- Every value reaches `run:` through `env`; there's no `${{ }}` inside scripts.

Document the workflow and its caller in `docs/how-to/automate-first-party-releases.md` and `docs/reference/workflows-and-config.md`.

## Acceptance Criteria
```gherkin
Scenario: A pin PR that fell behind main is updated and merges itself
  Given a consumer with strict required checks and an open auto-merge platform-pins/platform-cdk PR
  When another PR merges into main
  Then the consumer's update-pin-prs workflow merges main into the pin PR with the App token
  And the PR's required checks re-run and auto-merge completes without a human

Scenario: Pin PRs waiting for review are not touched
  Given an open platform-pins/<provider> PR for a major release without auto-merge
  When main moves
  Then update-pin-prs leaves that PR unchanged
```

## Property Invariants
- None. Workflow only; covered by the reusable-workflow contract test.

## Mutation Testing Scope
- None. No Python domain code changes.

## Definition of Done
1. `reusable-update-pin-prs.yml` passes a contract test: `workflow_call`, `permissions: contents: read`, a pinned App-token action with `permission-workflows: write`, no `${{` in `run:`, an auto-merge-only filter, a non-failing `update-branch` call, no service-specific names, and `supply-chain` clean.
2. The how-to and reference document the caller.
3. `uv run pytest`, `uv run platform-ci invariants --all` and `uv run spec-ops health` pass.
