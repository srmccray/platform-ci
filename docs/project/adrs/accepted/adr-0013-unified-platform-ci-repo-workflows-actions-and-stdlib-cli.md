# ADR-0013: Unified `platform-ci` Repository for Workflows, Actions, and Stdlib CLI

## Status
Accepted

## Date
2026-12-21

## Context
Analysis of `identity-service` and `movie-ranking-v2` revealed ~75–95% duplication across `.github/workflows/*.yml` and ~1,000+ lines of duplicated `scripts/*.py` modules (`ci_invariants.py`, `supply_chain_invariants.py`, `specops_guard.py`, `simulate_deploy_iam.py`, `check_mutation_score.py`, `dependency_audit.py`). Splitting workflows and Python scripts into separate repositories would create cross-repo contract drift whenever a workflow step changes a CLI flag. Meanwhile, upstream `tyevans/spec-ops` must remain decoupled from `srmccray/*` AWS serverless conventions.

## Decision
1. House reusable GitHub Workflows (`.github/workflows/reusable-*.yml`), top-level Composite Actions (`actions/*`), and the `platform-ci` Python CLI package (`src/platform_ci/`) in one public repository: `srmccray/platform-ci`.
2. Keep `[project].dependencies = []` strictly pure Python 3.13 stdlib, with cloud SDKs (`boto3`) isolated under `[project.optional-dependencies] aws`.
3. Consumer repositories install `platform-ci` exclusively inside `[dependency-groups] dev` so `uv export --no-dev` production Lambda Docker builds remain zero-bloat.

## Consequences
- **Positive**: Workflow callers and CLI flags are version-locked in a single 40-char commit SHA; local preflight runs the exact same code as CI.
- **Negative**: `platform-ci` must stay public (on personal GitHub accounts) so private polyrepo services can invoke `workflow_call` and fetch via `uv sync` without per-repo PATs.
