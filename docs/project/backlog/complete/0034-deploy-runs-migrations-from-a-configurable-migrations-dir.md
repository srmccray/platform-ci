---
id: '0034'
title: Deploy runs migrations when a configurable migrations directory changes
status: Complete
prs: ["#5"]
dependencies: []
governing_adrs:
- ADR-0016
governing_prds:
- PRD-0007
governing_stories:
- US-0006
target_bc: scaffold
---

# TASK-0034: Deploy runs migrations when a configurable migrations directory changes

## Summary
`reusable-deploy-serverless.yml` runs `alembic upgrade head` only when `alembic/**` or `alembic.ini` changed, or on a `workflow_dispatch`. A consumer that keeps its migrations inside its package, such as local-weather's `src/observations/migrations` (`script_location = observations:migrations`), never matches that filter.

A push that adds a migration therefore deploys code that expects the new schema, and skips the migration. local-weather hit this on 2026-12-25: migrations `0002` and `0003` were skipped, and the hourly collector failed with `relation "forecast_vintages" does not exist` until a manual dispatch ran them.

Add an optional `migrations-dir` input, default `alembic`. The `alembic` paths filter becomes `<migrations-dir>/**` plus `alembic.ini`, so today's consumers see no change.

## Acceptance Criteria
```gherkin
Scenario: The default keeps today's filter
  Given a caller that does not set migrations-dir
  Then the alembic filter is 'alembic/**' and 'alembic.ini'

Scenario: A package-local migrations directory triggers migrations
  Given a caller with migrations-dir: src/observations/migrations
  Then the alembic filter is 'src/observations/migrations/**' and 'alembic.ini'
```

## Property Invariants
- None. The change is a workflow declaration.

## Mutation Testing Scope
- No Python module changes.

## Definition of Done
1. A workflow contract test confirms the input is declared as a string defaulting to `alembic`, the filter uses it, and `alembic.ini` stays in the filter.
2. The workflow reference documents the input.
3. `uv run pytest`, `uv run platform-ci invariants --all` and `uv run spec-ops health` pass.

## Completion Evidence (2026-12-25)

Shipped in #5 and released as **v0.4.0**.

- `reusable-deploy-serverless.yml` takes a `migrations-dir` input (default `alembic`). The paths filter is `'<migrations-dir>/**'` plus `alembic.ini`.
- Test: `test_migrations_dir_input_drives_the_alembic_filter`.
- **Consumer proof:** local-weather bumped to v0.4.0 (local-weather #35) and passes `migrations-dir: src/observations/migrations` (local-weather #37). That deploy's "Run Alembic migrations via SSM" step ran its migration 0004 on a normal push, with no `workflow_dispatch`. Before, local-weather's F2 migrations had been skipped in prod.
