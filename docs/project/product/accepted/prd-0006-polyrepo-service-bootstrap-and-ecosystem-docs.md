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
2. `uv run platform-ci hooks install [--repo <dir>] [--check]` installs or verifies `pre-commit`, `commit-msg` (`specops-guard --verify-commit-msg`), and `pre-push` using `git rev-parse --git-path hooks` so SpecOps `.worktrees/<task-id>` sandboxes work identically to main checkouts.
3. `docs/explanation/polyrepo-audit-and-extraction-blueprint.md` and Diataxis how-to guides document the polyrepo topology, `platform-ci` + `platform-cdk` contracts, and staged cutover of `movie-ranking-v2` first and `identity-service` second under the upstream-first 40-char SHA release workflow.

## What this does not do

- Overwrite existing domain source code (`src/`), existing `docs/project/` artifacts, or lockfiles without explicit user flags.

## Checkable Outcomes

1. Running `uv run platform-ci bootstrap --dir <tmp> --ci-sha <40-char-sha>` creates all template files and exits `0`, and running `uv run platform-ci supply-chain` against `<tmp>` exits `0`.
2. Running `uv run platform-ci bootstrap --check` exits `0` when a repo matches its expected template state and exits `1` on drift.
3. `uv run spec-ops docs build` exits `0` with all Diataxis polyrepo guides compiled.
4. `uv run platform-ci invariants --all` and `uv run platform-ci supply-chain` pass against `[tool.platform_ci]` consumer profiles for `movie-ranking-v2` and `identity-service` with zero `uv export --no-dev` runtime dependencies and preserved branch-protection check names.

## Linked User Stories

- [`US-0008`: Bootstrap a polyrepo service and sync worktree-safe SpecOps git hooks](../../user_stories/accepted/us-0008-bootstrap-a-polyrepo-service-and-sync-worktree-saf.md)
- [`US-0009`: Migrate movie-ranking-v2 and then identity-service onto SHA-pinned platform-ci`](../../user_stories/accepted/us-0009-migrate-movie-ranking-v2-and-then-identity-service.md)
- [`US-0010`: Onboard autonomous agents and new polyrepo projects with drift-checked documentation](../../user_stories/accepted/us-0010-onboard-autonomous-agents-and-new-polyrepo-projects.md)

## Implementing Backlog Tasks

- [`TASK-0013`: Worktree-safe git hook installer and polyrepo service bootstrap CLI](../../backlog/complete/0013-worktree-safe-git-hook-installer-and-polyrepo-serv.md)
- [`TASK-0014`: Diataxis polyrepo migration guides CLI reference specs and cutover runbooks](../../backlog/complete/0014-diataxis-polyrepo-migration-guides-cli-reference-s.md)
- [`TASK-0015`: Harden CLI AWS IAM ARNs specops-guard commit gate hooks and supply-chain sync for consumer cutover](../../backlog/complete/0015-harden-cli-aws-iam-arns-specops-commit-gate-hooks-.md)
- [`TASK-0017`: Execute movie-ranking-v2 Milestone 17 SpecOps cutover onto SHA-pinned platform-ci](../../backlog/complete/0017-execute-movie-ranking-v2-milestone-17-cutover-onto.md)
- [`TASK-0018`: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity](../../backlog/complete/0018-harden-cli-hooks-and-workflows-for-uv-workspace-po.md)
- [`TASK-0019`: Execute identity-service Milestone 6 cutover onto SHA-pinned platform-ci](../../backlog/complete/0019-execute-identity-service-milestone-6-cutover-onto-.md)
- [`TASK-0020`: Author root README, AI agent polyrepo onboarding playbook, and drift-checked technical reference docs](../../backlog/complete/0020-author-root-readme-agent-polyrepo-onboarding-and-syn.md)
