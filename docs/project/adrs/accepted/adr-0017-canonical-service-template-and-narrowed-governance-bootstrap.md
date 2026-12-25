# ADR-0017: Canonical Service Template and Narrowed Governance Bootstrap

## Status
Accepted

## Date
2026-12-25

## Context
Amends [ADR-0015](adr-0015-decentralized-per-repo-specops-and-upstream-first-releases.md) and [ADR-0016](adr-0016-tagged-first-party-releases-and-push-triggered-pin-bumps.md).

`platform-ci bootstrap` previously emitted 9 files including a single-job `ci.yml`, `deploy.yml`, `canary.yml`, and a single-stage `Dockerfile`. Real production services (`identity-service`, `movie-ranking-v2`, `local-weather`) outgrew those string templates: they use multi-stage bytecode-compiled ARM64 `Dockerfile`s supporting git-SHA `identity-client`, 4-job `ci.yml` pipelines, `bump-pins.yml` / `update-pin-prs.yml`, and `platform-cdk` stacks. Maintaining full-stack app templates inside Python strings in `bootstrap.py` cannot self-test `cdk synth`, `docker build`, `npm ci`, or Playwright.

## Decision
1. **Canonical full-stack starter (`srmccray/project-template`)**: New serverless services start from `srmccray/project-template` (with `scripts/init_project.py`), which runs the full live stack in CI and receives automated `first-party-release` pin bumps from `platform-ci`, `platform-cdk`, and `identity-service`.
2. **Narrow `platform-ci bootstrap` to repo-agnostic governance**: Keep `bootstrap` for non-template / construct / library repositories, emitting only:
   - `.github/dependabot.yml` (`open-pull-requests-limit: 0`)
   - `.github/workflows/bump-pins.yml`
   - `.github/workflows/update-pin-prs.yml`
   - `.github/workflows/mutation.yml`
   - `.github/workflows/deploy-pages.yml`
   - `.github/workflows/dependency-audit.yml`
   - `AGENTS.md` custom invariants (`ADR-0013`–`ADR-0016`)
   Retain existing CLI flags (`--stack-name` accepted as an optional no-op) for backwards compatibility.
3. **Graceful unconfigured App secrets**: `reusable-bump-pins.yml` and `reusable-update-pin-prs.yml` treat `client-id` / `private-key` as optional (`required: false`) and exit `0` with a `::warning::` when unset, so newly bootstrapped repositories do not fail `main` pushes before App secrets are configured. `reusable-release.yml` tolerates per-consumer dispatch failures with `::warning::` so a new consumer pending App installation does not block sibling dispatches.

## Consequences
- **Positive**: Zero stale `ci.yml` / `Dockerfile` string templates in `platform-ci`; `srmccray/project-template` becomes an evergreen CI-tested canary for all three upstream providers.
- **Negative**: Existing callers that relied on `platform-ci bootstrap` to generate `ci.yml` or `Dockerfile` must use `srmccray/project-template` instead.
