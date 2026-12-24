---
id: '0002'
title: File length limits DDD AST purity and BC DAG domain engine
status: Complete
prs:
  - "#2"
governing_adrs:
- ADR-0002
- ADR-0003
- ADR-0006
- ADR-0007
- ADR-0009
governing_prds:
- PRD-0001
governing_stories:
- US-0001
target_bc: invariants
---

# TASK-0002: File length limits DDD AST purity and BC DAG domain engine

## Summary
Implement pure domain rules in `src/platform_ci/invariants/` for configurable file length enforcement (`max_lines=499`, `warn_lines=400`, `grandfathered`, `source_roots`, `ignore_dirs`), AST DDD domain purity (`*/domain.py` synced with `[tool.mutmut] only_mutate` + `extra_domain_modules` importing zero infra packages), and configurable `allowed_bc_deps` bounded-context DAG enforcement. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `check_file_limits()` reports hard violations (`>499`) and proactive warnings (`>=400`) while honoring `grandfathered` and `ignore_dirs`.
2. `check_ddd_purity()` verifies `*/domain.py` sync with `[tool.mutmut] only_mutate` and flags forbidden infra imports (`fastapi`, `starlette`, `sqlalchemy`, `httpx`, `boto3`, `alembic`, `identity_client`).
3. `check_bounded_context_dag()` enforces configurable `allowed_bc_deps` across `bc_names` with zero cycles.

## Acceptance Criteria

```gherkin
Scenario: File length, DDD purity, and BC DAG domain checks detect violations
  Given a repository with a 505-line file, a domain.py importing sqlalchemy, and a core module importing a sibling BC
  When Robin runs the invariants domain checks
  Then structured Finding objects are returned for each violation while grandfathered files are skipped
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `check_file_limits` and `check_bounded_context_dag` monotonically report violations for generated line counts and random DAG edge graphs.

## Mutation Testing Scope
- `src/platform_ci/invariants/architecture.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox unit, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/invariants/architecture.py`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
