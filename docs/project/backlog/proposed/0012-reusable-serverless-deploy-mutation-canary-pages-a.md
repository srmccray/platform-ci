---
id: '0012'
title: Reusable serverless deploy mutation canary pages and dependency-audit workflows
status: Proposed
created: 2026-12-23
target_bc: cli
dependencies:
  - TASK-0006
  - TASK-0009
  - TASK-0011
governing_adrs:
  - ADR-0004
  - ADR-0009
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0005
governing_stories:
  - US-0007
---

# TASK-0012: Reusable serverless deploy mutation canary pages and dependency-audit workflows

## Summary
Author `.github/workflows/reusable-deploy-serverless.yml`, `reusable-mutation.yml`, `reusable-canary.yml`, `reusable-deploy-pages.yml`, and `reusable-dependency-audit.yml` using `on: workflow_call` with parameterized inputs/secrets, `DATABASE_URL_UNPOOLED` fallback, two-tier S3 cache sync + empty-bucket bootstrap, automatic Lambda `live` alias rollback, and 100% 40-char SHA / `@sha256:` pinning. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. All 5 `reusable-*.yml` workflows pass `uv run platform-ci supply-chain` with zero violations.
2. `reusable-deploy-serverless.yml` parameterizes stack name, SSM prefix, region, bucket/URL output keys, static dir/build cmd/excludes, and smoke check flags with zero hardcoded service names.
3. YAML contract tests verify every `workflow_call` input, secret, and permission block.

## Acceptance Criteria

```gherkin
Scenario: Reusable workflows satisfy supply-chain pinning and workflow_call contracts
  Given the five reusable-*.yml workflows under .github/workflows/
  When Ops runs `uv run platform-ci supply-chain` and YAML contract tests
  Then all workflows pass with zero hardcoded service names and 100% immutable pins
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify workflow input-validation helpers reject missing required inputs or unpinned `uses:` strings across generated YAML snippets.

## Mutation Testing Scope
- `tests/test_reusable_workflows.py` (`workflow_call` schema, permissions, and rollback contract tests).

## Definition of Done
1. `uv run platform-ci supply-chain` and `uv run pytest` pass cleanly.
2. `uv run spec-ops health` and `uv lock --check` pass cleanly.
3. Caller workflow examples fit within <=35 lines (`mutation`, `canary`, `deploy-pages`, `dependency-audit`) and <=55 lines (`deploy`).
