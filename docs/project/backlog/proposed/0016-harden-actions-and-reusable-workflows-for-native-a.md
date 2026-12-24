---
id: '0016'
title: Harden composite actions and reusable workflows for native ARM64 and movie-ranking-v2 deploy parity
status: Proposed
created: 2026-12-23
target_bc: cli
dependencies:
  - TASK-0011
  - TASK-0012
  - TASK-0015
governing_adrs:
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0005
governing_stories:
  - US-0007
  - US-0009
---

# TASK-0016: Harden composite actions and reusable workflows for native ARM64 and movie-ranking-v2 deploy parity

## Summary
Upgrade `actions/*` and `.github/workflows/reusable-*.yml` to match `movie-ranking-v2`'s production CI/CD behavior and publish `platform-ci` `main` to GitHub (`srmccray/platform-ci`):
1. **`actions/setup-toolchain/action.yml`**: Add `sync` (`default: "true"`) and optional `node-cache-dependency-path`.
2. **`actions/verify-lambda-container/action.yml`**: Add `use-qemu` (`default: "false"` for native `ubuntu-24.04-arm`), `python-bin` (`default: "/var/lang/bin/python3"`), `default-test-env` (`default: "true"`), `smoke-env`, and default `handler-module: "lambda_handler:handler"`.
3. **`reusable-deploy-serverless.yml`**: Parameterize `runner` (`ubuntu-24.04-arm`), `AWS_PREFLIGHT_ROLE_ARN` + `AWS_DEPLOY_ROLE_ARN` (graceful skip when unconfigured), CloudFormation stack outputs (`SiteBucketName`, `LambdaFunctionName`, `DistributionId`, `EcrRepositoryUri`, `DomainUrl`), CDK env vars (`DOMAIN_NAME`, `HOSTED_ZONE_ID`, `ACM_CERTIFICATE_ARN`), `alembic`-only migration gating, empty-bucket bootstrap detection, and `live` alias rollback.
4. **`reusable-canary.yml`**: Add `check-db-mode` (`always`, `never`, `daily-hour`), `check-db-hour-utc`, and `dispatch-check-db` for Neon wakeup cost control.
5. **Publish `srmccray/platform-ci`**: Push `main` and verify `CI Quality Gate (platform-ci)` passes on GitHub. Keep all files strictly under 400 lines (`ADR-0002`).

## Checkable Outcomes
1. `uv run platform-ci supply-chain` and YAML contract tests pass with 100% 40-char SHAs and `@sha256:` digests.
2. `reusable-deploy-serverless.yml` and `reusable-canary.yml` expose all required inputs/secrets with zero hardcoded service names.
3. `srmccray/platform-ci` `main` is pushed to GitHub with a green `CI Quality Gate (platform-ci)` run.

## Acceptance Criteria

```gherkin
Scenario: Hardened composite actions and reusable workflows support native ARM64 and canary DB scheduling
  Given updated actions/setup-toolchain, actions/verify-lambda-container, reusable-deploy-serverless.yml, and reusable-canary.yml
  When Ops runs `uv run platform-ci supply-chain` and YAML contract tests
  Then all contracts pass with native ARM64 support, daily-hour canary control, and zero hardcoded service names
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify canary `check-db-mode` and action SHA/digest validators reject mutable tags across randomized inputs.

## Mutation Testing Scope
- `tests/test_composite_actions.py`, `tests/test_reusable_workflows.py`.

## Definition of Done
1. `uv run platform-ci supply-chain`, `uv run pytest`, `uv run ruff check src tests`, `uv run mypy src`, and `uv run spec-ops health` pass cleanly.
2. `srmccray/platform-ci` `main` pushed and verified green in GitHub Actions.
