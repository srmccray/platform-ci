---
id: '0016'
title: Migrate identity-service onto SHA-pinned platform-ci workflows hooks and CLI
status: Proposed
created: 2026-12-23
target_bc: scaffold
dependencies:
  - TASK-0015
governing_adrs:
  - ADR-0003
  - ADR-0005
  - ADR-0011
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0005
  - PRD-0006
  - PRD-0007
governing_stories:
  - US-0007
  - US-0008
  - US-0009
---

# TASK-0016: Migrate identity-service onto SHA-pinned platform-ci workflows hooks and CLI

## Summary
Execute the second consumer cutover (`identity-service`, gated after `TASK-0015` succeeds) onto 40-char SHA-pinned `srmccray/platform-ci` (`ADR-0015`): add an `identity-service` consumer-profile parity test in `platform-ci`, then open the downstream SpecOps task in `identity-service` pinning `platform-ci` in `[dependency-groups] dev`, configuring `[tool.platform_ci]` (`node_dirs=["infra"]`, `cdn_html_globs=["portal/**/*.html"]`, `IdentityServiceStack`, `PortalBucketName`, `portal/`), deleting duplicated `scripts/*.py` + `scripts/hooks/*`, installing `pre-commit` + `commit-msg` + `pre-push` via `platform-ci hooks install`, enabling `specops-guard` + DDD AST + resource-scoped S3 IAM simulation, and swapping workflows to thin `reusable-*.yml` callers (`check-oidc: true`) while preserving `SpecOps Invariant & Health Check`, `Test & SpecOps Gate`, and `PostgreSQL Alembic Migration Gate`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `uv run platform-ci invariants --all`, `uv run platform-ci supply-chain`, and `uv run platform-ci specops-guard --check-graph` pass on `identity-service` configuration with zero `uv export --no-dev` runtime bloat.
2. `identity-service` replaces duplicated `scripts/*.py` and 360-line deploy/pages/mutation/canary/dependency-audit workflows with SHA-pinned `reusable-*.yml` callers and gains `commit-msg` `SpecOps-Task` enforcement + resource-scoped IAM simulation.
3. Live `auth.stephenmccray.com` OIDC/JWKS smoke check and all required branch-protection status checks pass cleanly.

## Acceptance Criteria

```gherkin
Scenario: Second consumer cutover of identity-service upgrades SpecOps and IAM gates without breaking status checks
  Given TASK-0015 completed and identity-service configured with [dependency-groups] dev platform-ci SHA pin and [tool.platform_ci] overrides
  When Dev runs `uv run platform-ci invariants --all`, `uv run platform-ci supply-chain`, `uv run platform-ci specops-guard --check-graph`, and `uv run platform-ci hooks install --check`
  Then all checks exit 0, uv export --no-dev contains zero platform-ci packages, and OIDC smoke + branch-protection checks pass
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `identity-service` `[tool.platform_ci]` consumer config parsing preserves `node_dirs`, `cdn_html_globs`, and `aws` stack/bucket/OIDC parameters across randomized inputs.

## Mutation Testing Scope
- Consumer preset & cutover parity tests in `tests/test_consumer_profiles.py` (`>= 80%` `mutmut` kill score on `src/platform_ci/scaffold/`).

## Definition of Done
1. Consumer preset parity tests and `uv run pytest` pass cleanly in `platform-ci`.
2. Downstream `identity-service` cutover PR merges with `SpecOps-Task`, `ci.yml`, `aws-preflight`, and live `auth.stephenmccray.com` OIDC/JWKS smoke checks passing.
3. `uv run spec-ops health`, `uv run ruff check src tests`, `uv run mypy src`, and `uv lock --check` pass cleanly.
