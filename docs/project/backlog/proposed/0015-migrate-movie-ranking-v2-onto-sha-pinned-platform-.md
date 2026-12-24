---
id: '0015'
title: Migrate movie-ranking-v2 onto SHA-pinned platform-ci workflows hooks and CLI
status: Proposed
created: 2026-12-23
target_bc: scaffold
dependencies:
  - TASK-0012
  - TASK-0013
  - TASK-0014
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

# TASK-0015: Migrate movie-ranking-v2 onto SHA-pinned platform-ci workflows hooks and CLI

## Summary
Execute the canary consumer cutover of `movie-ranking-v2` onto 40-char SHA-pinned `srmccray/platform-ci` (`ADR-0015`): add a `movie-ranking-v2` consumer-profile parity test in `platform-ci`, then open the downstream SpecOps task in `movie-ranking-v2` pinning `platform-ci` in `[dependency-groups] dev`, configuring `[tool.platform_ci]` (`node_dirs=["infra", "web"]`, `grandfathered=["web/src/api/schema.generated.ts"]`, 6-BC DAG, `css_styles_dir="web/src/styles"`, `git_sha_packages=["identity-client"]`, `MovieRankingV2Stack`), deleting duplicated `scripts/*.py` + `.github/actions/setup-python-uv` + `scripts/hooks/*`, installing worktree-safe hooks (`platform-ci hooks install`), swapping workflows to thin `reusable-*.yml` callers + `dependency-audit.yml`, and composing `actions/*` in `ci.yml` while preserving `SpecOps Invariant & Health Check`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `uv run platform-ci invariants --all` and `uv run platform-ci supply-chain` pass on `movie-ranking-v2` configuration with zero `uv export --no-dev` runtime bloat.
2. `movie-ranking-v2` replaces duplicated `scripts/*.py` and 300-line deploy/pages/mutation/canary workflows with SHA-pinned `reusable-*.yml` callers and gains `dependency-audit.yml` + worktree-safe hooks.
3. Live `movies.stephenmccray.com` post-merge smoke check and `SpecOps Invariant & Health Check` branch-protection status check pass cleanly.

## Acceptance Criteria

```gherkin
Scenario: Canary cutover of movie-ranking-v2 preserves all checks and removes duplicated CI scripts
  Given movie-ranking-v2 configured with [dependency-groups] dev platform-ci SHA pin and [tool.platform_ci] overrides
  When Dev runs `uv run platform-ci invariants --all`, `uv run platform-ci supply-chain`, and `uv run platform-ci hooks install --check`
  Then all checks exit 0, uv export --no-dev contains zero platform-ci packages, and reusable workflows deploy cleanly
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `movie-ranking-v2` `[tool.platform_ci]` consumer config parsing preserves `node_dirs`, `grandfathered`, `allowed_bc_deps`, and `git_sha_packages` invariants across randomized inputs.

## Mutation Testing Scope
- Consumer preset & cutover parity tests in `tests/test_consumer_profiles.py` (`>= 80%` `mutmut` kill score on `src/platform_ci/scaffold/`).

## Definition of Done
1. Consumer preset parity tests and `uv run pytest` pass cleanly in `platform-ci`.
2. Downstream `movie-ranking-v2` cutover PR merges with `SpecOps-Task`, `ci.yml`, `aws-preflight`, and live `movies.stephenmccray.com` smoke checks passing.
3. `uv run spec-ops health`, `uv run ruff check src tests`, `uv run mypy src`, and `uv lock --check` pass cleanly.
