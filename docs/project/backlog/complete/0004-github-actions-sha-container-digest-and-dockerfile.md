---
id: '0004'
title: GitHub Actions SHA container digest and Dockerfile wheel-hash verifier
status: Complete
prs:
  - "#4"
governing_adrs:
- ADR-0003
- ADR-0006
- ADR-0009
- ADR-0011
- ADR-0014
governing_prds:
- PRD-0002
governing_stories:
- US-0002
target_bc: supply_chain
---

# TASK-0004: GitHub Actions SHA container digest and Dockerfile wheel-hash verifier

## Summary
Implement pure domain checks in `src/platform_ci/supply_chain/` validating 40-char hex SHA `uses:` pins across `.github/workflows/*.y*ml`, `.github/actions/**/*.y*ml`, and top-level `actions/**/*.y*ml`, forbidding `version: "latest"`, requiring `@sha256:` digests in `Dockerfile`, workflows, and `*compose*.y*ml`, and enforcing `--require-hashes` (forbidding `--no-hashes`) on `uv pip install`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `is_sha_pinned_action()` accepts 40-char hex SHAs, `./` local actions, and `docker://...@sha256:` refs while rejecting mutable tags.
2. `find_unpinned_github_actions()` scans both `.github/` and top-level `actions/` YAML files and rejects `version: "latest"`.
3. `find_unpinned_docker_images()` enforces `@sha256:` digests and `--require-hashes` / `--no-deps` rules on `uv pip install`.

## Acceptance Criteria

```gherkin
Scenario: Actions SHA and container digest checks reject mutable tags and unhashed wheels
  Given a repository with a mutable Action tag in actions/ or .github/workflows/, a Dockerfile without @sha256:, or a --no-hashes wheel install
  When Robin runs the supply-chain Actions and container verifiers
  Then violations are reported with file paths and line numbers
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `is_sha_pinned_action` and `is_digest_pinned_image` accept only valid 40-char hex SHAs and 64-char sha256 digests across randomized strings.

## Mutation Testing Scope
- `src/platform_ci/supply_chain/actions_and_containers.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox unit, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/supply_chain/actions_and_containers.py`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
