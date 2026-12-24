---
id: '0001'
title: Initial Architecture Spike and System Foundation
status: Refined
created: 2026-09-29
target_bc: core
dependencies: []
governing_adrs:
  - ADR-0001
  - ADR-0002
  - ADR-0003
  - ADR-0007
  - ADR-0009
  - ADR-0013
governing_prds:
  - PRD-0001
governing_stories:
  - US-0001
---

# TASK-0001: Initial Architecture Spike and System Foundation

## Summary
Establish `platform_ci.core.config` (`PlatformCiConfig` `tomllib` loader for `[tool.platform_ci.*]` in `pyproject.toml`), `platform_ci.core.models` (immutable `Finding` and `CheckReport` text/`--json` serializers), and dynamic `importlib` `register_cli(subparsers)` plugin discovery in `platform_ci.cli.main` so each bounded context registers its own subcommands without cross-branch merge conflicts. Keep all source and test files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `PlatformCiConfig.from_pyproject(root)` loads `[tool.platform_ci.invariants]`, `[tool.platform_ci.supply_chain]`, and `[tool.platform_ci.aws]` with stdlib `tomllib` and sensible defaults when absent.
2. `Finding` and `CheckReport` serialize deterministically to human-readable text and `--json` output.
3. `platform_ci.cli.main` discovers `platform_ci.<bc>.cli:register_cli(subparsers)` via `importlib` while keeping `platform-ci --version` pure stdlib with zero `boto3` imports.

## Acceptance Criteria

```gherkin
Scenario: Core config loader and dynamic CLI plugin discovery initialize cleanly
  Given a repository with a pyproject.toml defining [tool.platform_ci] overrides
  When Dev runs `uv run platform-ci --version` and loads PlatformCiConfig
  Then the CLI exits 0 without importing boto3 and PlatformCiConfig reflects the configured overrides
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `PlatformCiConfig` parsing and `CheckReport` serialization preserve invariants across randomized `[tool.platform_ci]` tables and finding lists.

## Mutation Testing Scope
- `src/platform_ci/core/config.py`, `src/platform_ci/core/models.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox frontdoor tests and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/core/`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, `uv run mypy src`, and `uv lock --check` pass cleanly.
