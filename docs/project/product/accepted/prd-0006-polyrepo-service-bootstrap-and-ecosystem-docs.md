---
id: '0006'
title: Polyrepo Service Bootstrap and Ecosystem Docs
status: Accepted
created: 2026-12-21
target_persona: Dev
component: scaffold
---

# PRD-0006 — Polyrepo Service Bootstrap and Ecosystem Docs

## Who this is for

- **Dev**: Spins up Project #3 (and maintains `identity-service`, `movie-ranking-v2`, and `platform-cdk`) with consistent SpecOps hooks, ADR-0014 guardrails, and SHA-pinned workflow callers.

## What the person cannot do today

- Starting a new service requires manually copying `.github/dependabot.yml`, workflow stubs, `scripts/hooks/*`, `Dockerfile`, and `AGENTS.md` custom invariants from an existing repo.

## What good looks like

1. `uv run platform-ci bootstrap` generates or verifies (`--check`, `--dry-run`) polyrepo scaffolding inside a target repository: `.github/dependabot.yml` (`open-pull-requests-limit: 0`), thin `.github/workflows/*.yml` callers pinned to `srmccray/platform-ci@<sha>`, git hooks (`pre-commit`, `commit-msg`, `pre-push`), `AGENTS.md` custom invariants block, and digest-pinned ARM64 Lambda `Dockerfile` template.
2. `docs/explanation/polyrepo-audit-and-extraction-blueprint.md` and Diataxis how-to guides document the polyrepo topology, `platform-ci` + `platform-cdk` contracts, and upstream-first release workflow.

## What this does not do

- Overwrite existing domain source code (`src/`), existing `docs/project/` artifacts, or lockfiles without explicit user flags.

## Checkable Outcomes

1. Running `uv run platform-ci bootstrap --dir <tmp> --ci-sha <40-char-sha>` creates all template files and exits `0`, and running `uv run platform-ci supply-chain` against `<tmp>` exits `0`.
2. Running `uv run platform-ci bootstrap --check` exits `0` when a repo matches its expected template state and exits `1` on drift.
3. `uv run spec-ops docs build` exits `0` with all Diataxis polyrepo guides compiled.

## Linked User Stories

<!-- Added when decomposed into vertical slices -->

## Implementing Backlog Tasks

<!-- Added when decomposed into vertical slices -->
