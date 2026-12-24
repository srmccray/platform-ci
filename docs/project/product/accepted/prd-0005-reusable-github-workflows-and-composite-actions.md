---
id: '0005'
title: Reusable GitHub Workflows and Composite Actions
status: Accepted
created: 2026-12-21
target_persona: Ops
component: cli
---

# PRD-0005 — Reusable GitHub Workflows and Composite Actions

## Who this is for

- **Ops**: Operates CI, AWS serverless deploys, synthetic canaries, mutation testing, GitHub Pages docs, and dependency audits across `identity-service`, `movie-ranking-v2`, `platform-cdk`, and Project #3 from one SHA-pinned repository.

## What the person cannot do today

- Both `identity-service` and `movie-ranking-v2` duplicate ~300-line `deploy.yml` workflows and `mutation.yml`/`canary.yml`/`deploy-pages.yml` files, causing `dependency-audit.yml` and Trivy container scanning in `deploy.yml` to drift out of sync.

## What good looks like

1. **Top-level Composite Actions (`actions/*`)** provide composable building blocks for per-repo `ci.yml` workflows:
   - `actions/setup-toolchain/action.yml`: SHA-pinned `astral-sh/setup-uv` (`0.9.26`), `actions/setup-python` (`3.13`), optional `actions/setup-node` (`22`), and `uv sync --locked`.
   - `actions/verify-lambda-container/action.yml`: QEMU ARM64 setup, `--provenance=false` Docker build, `lambda_smoke.py` invocation, and digest-pinned `aquasec/trivy:0.58.2@sha256:665030f4d33a82c1e8d9d5e0453365842236723c1ee5cc3becca698268e66a56` `CRITICAL` `--ignore-unfixed` scan.
   - `actions/verify-cdk/action.yml`: `npm ci --ignore-scripts`, `npm audit --audit-level=high`, test execution, and offline `npx cdk synth --quiet`.
2. **Reusable Workflows (`.github/workflows/reusable-*.yml`)** via `on: workflow_call`:
   - `reusable-deploy-serverless.yml`: Parameterized by `stack-name`, `ssm-prefix`, `aws-region`, `bucket-output-key`, `url-output-key`, `static-dir`, `static-build-cmd`, `static-exclude-args`, `smoke-base-url`, and `smoke-script`, encapsulating PR `aws-preflight`, path-filtered deploy scope, optional CDK deploy, SSM `DATABASE_URL_UNPOOLED` (with `DATABASE_URL` fallback) Alembic migrations, two-tier S3 cache sync (`index.html` at 300s, hashed assets immutable) with empty-bucket bootstrap detection, ARM64 ECR push, Lambda `live` alias promotion, CloudFront invalidation, and smoke check with automatic `live` alias rollback.
   - `reusable-mutation.yml`, `reusable-canary.yml`, `reusable-deploy-pages.yml`, and `reusable-dependency-audit.yml` covering the remaining scheduled/pages pipelines.

## What this does not do

- Hardcode repository-specific stack names, domains, or AWS account IDs inside `platform-ci` workflows.

## Checkable Outcomes

1. `uv run platform-ci supply-chain` reports `0` violations across all `.github/workflows/*.yml` and `actions/*/action.yml` files in `platform-ci` (100% 40-char Action SHAs and `@sha256:` digests).
2. Every `workflow_call` input/secret contract is documented and validated by YAML schema/structure tests in `tests/`.
3. Caller workflows in consumer repositories require <= 35 lines for `mutation.yml`, `canary.yml`, `deploy-pages.yml`, and `dependency-audit.yml`, and <= 55 lines for `deploy.yml`.

## Linked User Stories

- [`US-0007`: Compose service CI and serverless deploys from SHA-pinned actions and reusable workflows](../../user_stories/accepted/us-0007-compose-service-ci-and-serverless-deploys-from-sha.md)

## Implementing Backlog Tasks

- [`TASK-0011`: SHA-pinned composite actions and dogfooded platform-ci workflow self-gates](../../backlog/complete/0011-sha-pinned-composite-actions-and-dogfooded-platfor.md)
- [`TASK-0012`: Reusable serverless deploy mutation canary pages and dependency-audit workflows](../../backlog/complete/0012-reusable-serverless-deploy-mutation-canary-pages-a.md)
- [`TASK-0016`: Harden composite actions and reusable workflows for native ARM64 and movie-ranking-v2 deploy parity](../../backlog/complete/0016-harden-actions-and-reusable-workflows-for-native-a.md)
- [`TASK-0017`: Execute movie-ranking-v2 Milestone 17 SpecOps cutover onto SHA-pinned platform-ci](../../backlog/complete/0017-execute-movie-ranking-v2-milestone-17-cutover-onto.md)
- [`TASK-0018`: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity](../../backlog/complete/0018-harden-cli-hooks-and-workflows-for-uv-workspace-po.md)
- [`TASK-0019`: Execute identity-service Milestone 6 cutover onto SHA-pinned platform-ci](../../backlog/complete/0019-execute-identity-service-milestone-6-cutover-onto-.md)
