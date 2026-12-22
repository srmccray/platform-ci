---
id: '0001'
title: Unified SpecOps, DDD, and Architecture Invariants CLI
status: Accepted
created: 2026-12-21
target_persona: Robin
component: invariants
---

# PRD-0001 — Unified SpecOps, DDD, and Architecture Invariants CLI

## Who this is for

- **Robin**: Needs identical, configurable file-length, DDD AST purity, bounded-context DAG, registry, link, and secret checks across `identity-service`, `movie-ranking-v2`, `platform-cdk`, and future services without copying `scripts/ci_invariants.py`.

## What the person cannot do today

- `identity-service` (`scripts/ci_invariants.py`) checks file limits, IDs, registries, links, and supply-chain, while `movie-ranking-v2` added AST-based DDD domain purity, bounded-context DAG rules, `PRIORITY.md` sync, and secret pattern scanning that `identity-service` lacks.

## What good looks like

1. `uv run platform-ci invariants` consolidates the superset of `identity-service` and `movie-ranking-v2` invariant checks behind configurable flags (`--all`, `--file-limits`, `--ddd`, `--dag`, `--ids`, `--registries`, `--links`, `--secrets`) and `[tool.platform_ci]` in `pyproject.toml`.
2. File length enforcement supports configurable `source_roots`, `ignore_dirs`, `grandfathered` files (e.g., `web/src/api/schema.generated.ts`), hard limit (`>499`), and proactive warnings (`>=400`).
3. AST inspection verifies pure domain modules (`*/domain.py` plus configured extra paths) import zero infrastructure packages (`fastapi`, `starlette`, `sqlalchemy`, `httpx`, `boto3`, `alembic`, `identity_client`) and `core` imports zero sibling bounded contexts.

## What this does not do

- Mutate repository files or auto-edit `PRIORITY.md` during CI checks.

## Checkable Outcomes

1. `uv run platform-ci invariants --all` exits `0` on compliant repositories and exits `1` with file-path and line-level diagnostics for any file >499 lines, forbidden domain import, BC cycle, duplicate ID, missing `REGISTRY.md`/`PRIORITY.md` entry, broken relative Markdown link, or secret regex match (`PRIVATE KEY`, `AKIA...`, `ghp_...`).
2. Configuring `[tool.platform_ci.invariants]` in `pyproject.toml` overrides `source_roots`, `grandfathered`, `bc_names`, and `extra_domain_modules` without modifying `platform-ci` source code.
3. Hypothesis `@given(...)` property tests and `mutmut` mutation tests on `src/platform_ci/invariants/` achieve `>= 80%` mutant kill score.

## Linked User Stories

<!-- Added when decomposed into vertical slices -->

## Implementing Backlog Tasks

<!-- Added when decomposed into vertical slices -->
