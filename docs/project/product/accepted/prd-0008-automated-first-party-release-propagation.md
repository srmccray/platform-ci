---
id: '0008'
title: Automated First-Party Release Propagation
status: Accepted
created: 2026-12-24
target_persona: Dev
component: release
---

# PRD-0008 — Automated First-Party Release Propagation

## Who this is for

- **Dev**: Ships a fix in `platform-ci`, `platform-cdk` or `identity-client` and needs it running in every service without hand-editing SHAs in four repositories.
- **Robin**: Needs the automation to keep 40-char SHA pins, cross-file SHA parity and the SpecOps PR gate intact (ADR-0014, ADR-0016).

## What the person cannot do today

- Providers have no consistent release identifier: `platform-cdk` tags by hand, while `platform-ci` and `identity-client` are never tagged.
- Each upstream merge needs a downstream `TASK-YYYY`, a branch and a PR per consumer that rewrites SHAs across workflows, `package.json`, `pyproject.toml` and `Dockerfile`, then relocks. Consumers drift for days or weeks.
- `specops-guard --verify-pr` rejects a pin-only PR that has no `SpecOps-Task` trailer, so automation cannot open one.

## What good looks like

1. `uv run platform-ci release next-version --json` reports the current tag, the next semantic version and the bump level, based on conventional commits since the last tag (optionally scoped to a sub-package path).
2. `reusable-release.yml` tags a green `main`, publishes a GitHub release, and dispatches `first-party-release` to the configured consumers.
3. `uv run platform-ci bump-pins --repo <owner/name> --sha <sha> --tag <tag>` rewrites only that provider's SHA pins in the pin surface and reports the changed files.
4. `reusable-bump-pins.yml` relocks with the consumer's pinned toolchain, keeps one PR per provider up to date, and enables auto-merge for non-major bumps.
5. `uv run platform-ci specops-guard --verify-pr` accepts first-party pin-only PRs without a trailer when `first_party_owners` is configured, and still rejects any other non-docs change.

## What this does not do

- Automate third-party dependency updates or relax the `>= 7 day` cooldown for them (ADR-0014).
- Rewrite `package.json`/`pyproject.toml` version fields, or merge PRs itself; GitHub auto-merge waits for required checks.

## Checkable Outcomes

1. `release next-version` returns no release for docs/chore-only history, and the bump never decreases the version (Hypothesis).
2. `bump-pins` is idempotent and leaves every line that doesn't reference the provider byte-identical (Hypothesis).
3. A diff produced by `bump-pins` plus lockfile regeneration passes `specops-guard --verify-pr` without a trailer, while adding any other line fails it.

## Linked User Stories

- [`US-0011`: Propagate tagged first-party releases to consumers as gated pin-bump PRs](../../user_stories/accepted/us-0011-propagate-tagged-first-party-releases-to-consumers.md)

## Implementing Backlog Tasks

- [`TASK-0027`: Accept first-party pin-only PRs in specops-guard verify-pr](../../backlog/complete/0027-accept-first-party-pin-only-prs-in-specops-guard-ve.md)
- [`TASK-0028`: Release next-version CLI and reusable-release workflow](../../backlog/complete/0028-release-next-version-cli-and-reusable-release-workf.md)
- [`TASK-0029`: Bump-pins CLI and reusable-bump-pins workflow](../../backlog/complete/0029-bump-pins-cli-and-reusable-bump-pins-workflow.md)
- [`TASK-0030`: Document release-driving commit messages and automated pin bumps for agents](../../backlog/complete/0030-document-release-driving-commit-messages-and-automa.md)
- [`TASK-0031`: Narrow bootstrap to governance workflows and onboard project-template](../../backlog/complete/0031-narrow-bootstrap-to-governance-and-onboard-project-template.md)
- [`TASK-0032`: Reusable workflow keeps auto-merge pin PRs up to date with main](../../backlog/complete/0032-reusable-workflow-keeps-auto-merge-pin-prs-up-to-date.md)
