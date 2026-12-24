---
id: '0019'
title: Execute identity-service Milestone 6 cutover onto SHA-pinned platform-ci
status: Complete
prs:
  - "srmccray/identity-service#42"
  - "srmccray/identity-service#43"
  - "srmccray/identity-service#44"
  - "srmccray/identity-service#45"
  - "srmccray/identity-service#46"
created: 2026-12-23
target_bc: scaffold
dependencies:
  - TASK-0018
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

# TASK-0019: Execute identity-service Milestone 6 cutover onto SHA-pinned platform-ci

## Summary
Execute the second consumer cutover (`srmccray/identity-service`, Milestone 6) onto the published 40-char SHA of `srmccray/platform-ci` (`ADR-0015`):
1. Refine Milestone 6 SpecOps artifacts in `identity-service` via PR (`PRD-0010`, executable BDD user stories, `TASK-0076`, `TASK-0077`).
2. Execute `TASK-0076` PR: pin `platform-ci` in `[dependency-groups] dev` only, configure `[tool.platform_ci.*]`, switch `ci.yml` to `platform-ci` actions + CLI gates, install worktree-safe hooks, retire duplicated guardrail/hook scripts, and migrate tests to `platform_ci.*` public frontdoors.
3. Execute `TASK-0077` PR: relocate `"Test & SpecOps Gate"` and `"PostgreSQL Alembic Migration Gate"` into `ci.yml`, replace `deploy.yml`, `canary.yml`, `deploy-pages.yml`, `mutation.yml`, and `dependency-audit.yml` with thin SHA-pinned reusable callers, retire remaining extracted scripts, verify live deploy + `https://auth.stephenmccray.com` OIDC/JWKS/DB smoke checks, and close Milestone 6 via PR.
4. Record verified `identity-service` cutover notes in `platform-ci` Diataxis migration docs.

## Acceptance Criteria

```gherkin
Scenario: Second consumer cutover of identity-service upgrades SpecOps and IAM gates without breaking status checks
  Given TASK-0018 completed and identity-service configured with dev-only platform-ci SHA pin and [tool.platform_ci] overrides
  When Milestone 6 PRs merge and live deploy/canary workflows execute against https://auth.stephenmccray.com
  Then all three required status checks, uv export --no-dev zero-bloat checks, OIDC/JWKS/DB smoke checks, and platform-ci doc gates pass
```

## Hypothesis Invariant Properties
- `@given(...)`: Existing `tests/test_diataxis_docs.py` and `tests/test_consumer_profiles.py` verify doc links and consumer config invariants.

## Mutation Testing Scope
- `tests/test_diataxis_docs.py`, `tests/test_consumer_profiles.py`.

## Definition of Done
1. All `identity-service` Milestone 6 PRs merged and live `https://auth.stephenmccray.com` OIDC/JWKS/DB smoke check passes.
2. `platform-ci` migration docs updated and verified (`pytest`, `health`, `invariants --all`, `docs build`, pushed to `origin/main`).
