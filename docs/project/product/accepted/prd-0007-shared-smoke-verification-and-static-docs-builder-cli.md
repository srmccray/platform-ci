---
id: '0007'
title: Shared Smoke Verification and Static Docs Builder CLI
status: Accepted
created: 2026-12-23
target_persona: Ops
component: scaffold
---

# PRD-0007 — Shared Smoke Verification and Static Docs Builder CLI

## Who this is for

- **Ops**: Runs identical post-deploy HTTP smoke checks, offline Lambda container/archive smoke checks, and static Diataxis documentation builds across `identity-service`, `movie-ranking-v2`, `platform-ci`, and future services without duplicating ~600 lines of `scripts/smoke_check.py`, `scripts/lambda_smoke.py`, and `scripts/build_docs.py`.

## What the person cannot do today

- `identity-service` and `movie-ranking-v2` each maintain separate copies of `smoke_check.py` (193 vs 145 lines), `lambda_smoke.py` (110 vs 68 lines), and `build_docs.py` (305 vs 261 lines), while `platform-ci/.github/workflows/deploy-pages.yml` currently uploads raw `docs/` Markdown instead of compiled Diataxis HTML.

## What good looks like

1. `uv run platform-ci smoke-check` uses Python 3.13 stdlib `urllib.request` (zero `httpx` runtime bloat) with configurable retries, checking `/healthz` (plus `?check_db=true` accepting both `db == "ok"` and `db_checked is True`), root SPA/Portal HTML (`<!doctype html`/`<html`), and optional `--check-oidc` (`/.well-known/jwks.json` + `/.well-known/openid-configuration`).
2. `uv run platform-ci lambda-smoke` (and standalone stdlib `actions/verify-lambda-container/lambda_smoke.py` for `--no-dev` Lambda images) validates `--zip` / `--max-zip-mb` archive budgets and offline API Gateway v2 `/healthz` (plus optional `--check-oidc`) invocation.
3. `uv run platform-ci build-docs` compiles `docs/` Markdown (GFM tables, fenced code, rewritten `.html` links, Diataxis sidebar nav, and optional `openapi.json` copy) into static HTML for GitHub Pages.

## What this does not do

- Import service-specific FastAPI `composition` modules (like `export_openapi.py`) or manage local dev databases (`dev.py`, `e2e_harness.py`).

## Checkable Outcomes

1. `uv run platform-ci smoke-check --base-url <url> --json` exits `0` when `/healthz`, root HTML, and optional `--check-oidc` endpoints pass, and exits `1` with structured JSON diagnostics on failure.
2. `uv run platform-ci lambda-smoke --handler-module <mod> --max-zip-mb 35` exits `0` when the Lambda handler returns HTTP 200 on `/healthz` and the zip archive is within budget, and exits `1` otherwise.
3. `uv run platform-ci build-docs --docs-dir docs --out site --base-url /platform-ci/` compiles all Markdown pages into valid HTML with rewritten `.html` links and exits `0`.

## Linked User Stories

- [`US-0006`: Run zero-dependency HTTP smoke checks Lambda smoke checks and static docs builds](../../user_stories/accepted/us-0006-run-zero-dependency-http-smoke-checks-lambda-smoke.md)

## Implementing Backlog Tasks

- [`TASK-0010`: Zero-dependency HTTP smoke checker Lambda smoke harness and static docs builder](../../backlog/complete/0010-zero-dependency-http-smoke-checker-lambda-smoke-ha.md)
- [`TASK-0014`: Diataxis polyrepo migration guides CLI reference specs and cutover runbooks](../../backlog/complete/0014-diataxis-polyrepo-migration-guides-cli-reference-s.md)
- [`TASK-0015`: Harden CLI AWS IAM ARNs specops-guard commit gate hooks and supply-chain sync for consumer cutover](../../backlog/complete/0015-harden-cli-aws-iam-arns-specops-commit-gate-hooks-.md)
- [`TASK-0017`: Execute movie-ranking-v2 Milestone 17 SpecOps cutover onto SHA-pinned platform-ci](../../backlog/complete/0017-execute-movie-ranking-v2-milestone-17-cutover-onto.md)
- [`TASK-0018`: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity](../../backlog/complete/0018-harden-cli-hooks-and-workflows-for-uv-workspace-po.md)
- [`TASK-0019`: Execute identity-service Milestone 6 cutover onto SHA-pinned platform-ci](../../backlog/complete/0019-execute-identity-service-milestone-6-cutover-onto-.md)
- [`TASK-0033`: Smoke check accepts a sign-in redirect for gated SPAs](../../backlog/complete/0033-smoke-check-accepts-a-sign-in-redirect-for-gated-spas.md)
