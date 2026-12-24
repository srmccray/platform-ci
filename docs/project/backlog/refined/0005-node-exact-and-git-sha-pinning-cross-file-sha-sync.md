---
id: '0005'
title: Node exact and Git-SHA pinning cross-file SHA sync zero-uvx zero-CDN and CLI
status: Refined
created: 2026-12-23
target_bc: supply_chain
dependencies:
  - TASK-0001
  - TASK-0004
governing_adrs:
  - ADR-0003
  - ADR-0006
  - ADR-0009
  - ADR-0011
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0002
governing_stories:
  - US-0002
---

# TASK-0005: Node exact and Git-SHA pinning cross-file SHA sync zero-uvx zero-CDN and CLI

## Summary
Implement `is_exact_npm_version()` accepting exact `X.Y.Z` pins and `git+https://...#<40-char-sha>`, iterate over configurable `node_dirs` (including `"."` for `platform-cdk`), verify committed `package-lock.json` and `.npmrc` guards (`ignore-scripts=true`, `save-exact=true`, `package-lock=true`), generalize cross-file `git_sha_packages` SHA parity (`pyproject.toml`, `uv.lock`, `Dockerfile`), enforce zero bare `uvx` and zero external CDN HTML tags, and expose `uv run platform-ci supply-chain`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `is_exact_npm_version()` accepts `X.Y.Z` and `git+https://github.com/...#<40-char-hex>` while rejecting `^`, `~`, `>=`, `*`, `latest`, and unpinned git refs.
2. `find_unpinned_node_deps()` supports `"."`, `["infra"]`, and `["infra", "web"]` in `node_dirs`.
3. `uv run platform-ci supply-chain [--json]` exits `0` when compliant and `1` with file/line diagnostics on any violation.

## Acceptance Criteria

```gherkin
Scenario: Supply-chain CLI enforces Node Git-SHA pins, cross-file SHA sync, zero-uvx, and zero-CDN
  Given a repository with node_dirs containing git+https://...#<40-char-sha>, .npmrc guards, package-lock.json, and matching git_sha_packages SHAs
  When Robin runs `uv run platform-ci supply-chain`
  Then the command exits 0, and exits 1 if any SHA drifts, bare uvx appears, or an external CDN tag is present
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `is_exact_npm_version` rejects all semver range prefixes and unpinned git refs while accepting valid `X.Y.Z` and 40-char `#<sha>` git URLs.

## Mutation Testing Scope
- `src/platform_ci/supply_chain/node_and_policies.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/supply_chain/`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
