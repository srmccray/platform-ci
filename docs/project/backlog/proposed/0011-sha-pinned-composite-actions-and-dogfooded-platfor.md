---
id: '0011'
title: SHA-pinned composite actions and dogfooded platform-ci workflow self-gates
status: Proposed
created: 2026-12-23
target_bc: cli
dependencies:
  - TASK-0003
  - TASK-0005
  - TASK-0008
  - TASK-0010
governing_adrs:
  - ADR-0004
  - ADR-0010
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0005
governing_stories:
  - US-0007
---

# TASK-0011: SHA-pinned composite actions and dogfooded platform-ci workflow self-gates

## Summary
Author top-level composite actions (`actions/setup-toolchain/action.yml`, `actions/verify-lambda-container/action.yml` with bundled pure-stdlib `lambda_smoke.py` and digest-pinned Trivy scan, and `actions/verify-cdk/action.yml`), and upgrade `platform-ci/.github/workflows/ci.yml` and `deploy-pages.yml` to dogfood `platform-ci invariants`, `supply-chain`, `specops-guard`, and `build-docs`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `actions/setup-toolchain`, `actions/verify-lambda-container`, and `actions/verify-cdk` pass `uv run platform-ci supply-chain` with zero violations.
2. `actions/verify-lambda-container/lambda_smoke.py` executes standalone inside `--no-dev` Lambda images without requiring `platform-ci` at runtime.
3. `platform-ci/.github/workflows/ci.yml` and `deploy-pages.yml` dogfood `platform-ci` gates and compile Diataxis HTML for GitHub Pages.

## Acceptance Criteria

```gherkin
Scenario: Composite actions and dogfooded workflows pass supply-chain and schema tests
  Given actions/setup-toolchain, actions/verify-lambda-container, actions/verify-cdk, and updated .github/workflows/
  When Ops runs `uv run platform-ci supply-chain` and YAML contract tests
  Then all checks exit 0 with 100% 40-char Action SHAs and @sha256: digests
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify workflow/action YAML contract validators accept only valid 40-char SHA `uses:` and `@sha256:` image references.

## Mutation Testing Scope
- `tests/test_composite_actions.py` (YAML contract and `lambda_smoke.py` frontdoor verification).

## Definition of Done
1. `uv run platform-ci supply-chain` and `uv run pytest` pass cleanly.
2. `uv run spec-ops health` and `uv lock --check` pass cleanly.
3. All YAML inputs and outputs are documented and schema-tested.
