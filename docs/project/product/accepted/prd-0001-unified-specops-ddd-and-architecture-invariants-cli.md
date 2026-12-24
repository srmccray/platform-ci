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

1. `uv run platform-ci invariants` consolidates the superset of `identity-service` and `movie-ranking-v2` invariant checks behind configurable flags (`--all`, `--file-limits`, `--ddd`, `--dag`, `--ids`, `--registries`, `--links`, `--secrets`, `--css`) and `[tool.platform_ci]` in `pyproject.toml`.
2. File length enforcement supports configurable `source_roots`, `ignore_dirs`, `grandfathered` files (e.g., `web/src/api/schema.generated.ts`), hard limit (`>499`), and proactive warnings (`>=400`).
3. AST inspection verifies pure domain modules (`*/domain.py` synced with `[tool.mutmut] only_mutate` plus configured extra paths) import zero infrastructure packages (`fastapi`, `starlette`, `sqlalchemy`, `httpx`, `boto3`, `alembic`, `identity_client`), and bounded contexts obey configurable `allowed_bc_deps` DAG rules.
4. Optional CSS custom-property validation verifies every `var(--token)` in configured `css_styles_dir` stylesheets resolves to a defined `--token`.

## What this does not do

- Mutate repository files or auto-edit `PRIORITY.md` during CI checks.

## Checkable Outcomes

1. `uv run platform-ci invariants --all` exits `0` on compliant repositories and exits `1` with file-path and line-level diagnostics for any file >499 lines, forbidden domain import or `only_mutate` mismatch, BC cycle, duplicate ID, missing `REGISTRY.md`/`PRIORITY.md` entry, broken relative Markdown link, undefined CSS `var(--token)`, or secret regex match (`PRIVATE KEY`, `AKIA...`, `ghp_...`).
2. Configuring `[tool.platform_ci.invariants]` in `pyproject.toml` overrides `source_roots`, `grandfathered`, `bc_names`, `allowed_bc_deps`, `css_styles_dir`, and `extra_domain_modules` without modifying `platform-ci` source code.
3. Hypothesis `@given(...)` property tests and `mutmut` mutation tests on `src/platform_ci/invariants/` achieve `>= 80%` mutant kill score.

## Linked User Stories

- [`US-0001`: Enforce unified SpecOps DDD DAG CSS and secret invariants](../../user_stories/accepted/us-0001-enforce-unified-specops-ddd-dag-css-and-secret-inv.md)

## Implementing Backlog Tasks

- [`TASK-0001`: Initial Architecture Spike and System Foundation](../../backlog/complete/0001-initial-architecture-spike-and-setup.md)
- [`TASK-0002`: File length limits DDD AST purity and BC DAG domain engine](../../backlog/complete/0002-file-length-limits-ddd-ast-purity-and-bc-dag-domai.md)
- [`TASK-0003`: PMaC IDs registries PRIORITY sync links CSS tokens secrets and invariants CLI](../../backlog/complete/0003-pmac-ids-registries-priority-sync-links-css-tokens.md)
