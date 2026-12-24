---
id: '0018'
title: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity
status: Complete
prs: ["srmccray/platform-ci#18"]
created: 2026-12-23
target_bc: scaffold
dependencies:
  - TASK-0017
governing_adrs:
  - ADR-0003
  - ADR-0005
  - ADR-0009
  - ADR-0011
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0002
  - PRD-0003
  - PRD-0004
  - PRD-0005
  - PRD-0006
  - PRD-0007
governing_stories:
  - US-0002
  - US-0004
  - US-0006
  - US-0007
  - US-0008
  - US-0009
---

# TASK-0018: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity

## Summary
Harden `platform-ci` CLI, hooks, and reusable workflows for `identity-service` parity before executing the downstream Milestone 6 cutover (`TASK-0019`):
1. **Supply-Chain UV Workspace Dockerfile Support (`supply_chain/actions_and_containers.py`)**: Allow local path `--no-deps` `uv pip install` commands (e.g. `./packages/identity-client`) without requiring `--require-hashes`, while still rejecting un-hashed PyPI installs.
2. **SpecOps Graph & Link Parity (`invariants/pmac_and_security.py`, `specops_guard/`, `core/config.py`)**: Skip generated virtual routes (`visualizer`, `openapi.json`) in `check_markdown_links`, split comma-separated persona lists, accept `TASK-XXXX` / `US-XXXX` citations in PRDs, and add `[tool.platform_ci.specops_guard] require_prs_on_complete`.
3. **AWS Preflight Exact Bucket/Distribution Overrides (`aws_preflight/`, `core/config.py`)**: Add `--bucket-name` / `--distribution-id` overrides (plus `[tool.platform_ci.aws]` fields) for resource-scoped IAM simulation.
4. **Hooks & Reusable Workflows (`hooks.py`, `reusable-deploy-serverless.yml`, `reusable-dependency-audit.yml`)**: Add `bash -n` syntax checking for staged `*.sh` files in `pre-commit`; add `ses-source-email`, `alert-email`, `container-check-oidc`, zero-build `static-build-cmd: ""`, `packages/**` runtime filter, conditional preflight-role IAM simulation, and `--no-emit-workspace` export parity.

## Acceptance Criteria

```gherkin
Scenario: Hardened platform-ci CLI passes identity-service consumer profile parity checks
  Given an identity-service consumer profile with UV workspace Dockerfile, virtual doc routes, comma-separated personas, and zero-build portal configuration
  When Dev runs platform-ci invariants, supply-chain, specops-guard, aws-preflight, and hooks checks
  Then all parity checks pass and catch broken shell scripts or un-hashed PyPI Dockerfile installs
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify comma-separated persona parsing, `default_action_resources` bucket/distribution overrides, and `_is_local_no_deps_install` invariants across randomized inputs.

## Mutation Testing Scope
- `src/platform_ci/supply_chain/`, `src/platform_ci/specops_guard/`, `src/platform_ci/aws_preflight/`, `src/platform_ci/scaffold/` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. `identity-service` consumer profile BDD & Hypothesis parity tests pass cleanly in `tests/test_consumer_profiles.py`.
2. `uv run pytest`, `uv run ruff check src tests`, `uv run mypy src`, `uv run spec-ops health --architecture --security`, and `mutmut` (`>= 80%`) pass and GitHub CI is green.
