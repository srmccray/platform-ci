---
id: '0028'
title: "Release next-version CLI and reusable-release workflow"
status: Refined
created: 2026-12-24
target_bc: release
allows_dependencies: true
dependencies:
  - TASK-0027
governing_adrs:
  - ADR-0014
  - ADR-0016
governing_prds:
  - PRD-0008
governing_stories:
  - US-0011
---

# TASK-0028: Release next-version CLI and reusable-release workflow

## Summary
ADR-0016 clauses 1, 2 and 5. Add a `release` bounded context, the `platform-ci release next-version` command, and `reusable-release.yml`, which tags a green `main`, publishes a GitHub release and dispatches `first-party-release` to consumers. `allows_dependencies: true` covers the new `[tool.platform_ci.release]` table in `pyproject.toml`; no packages are added.

### Design
- `platform_ci.release.versioning` (pure): `parse_tag(tag, prefix)`, `classify_commit(message)` → `major|minor|patch|None`, `next_version(current, messages, initial)`.
  - Major: `type(scope)!:` subject or a `BREAKING CHANGE:`/`BREAKING-CHANGE:` footer. Minor: `feat`. Patch: `fix`, `perf`, `revert`. Major applies even below 1.0.0.
- CLI: `release next-version [--tag-prefix v] [--path <subdir>] [--initial-version 0.1.0] [--json]` reads the newest merged tag matching `<prefix>X.Y.Z` and `git log <tag>..HEAD [-- <path>]`. JSON fields: `current`, `next`, `bump`, `tag`, `sha`, `consumers`. Flags fall back to `[tool.platform_ci.release]` (`tag_prefix`, `path`, `initial_version`, `consumers`).
- `reusable-release.yml` (`workflow_call`, `contents: write`): checkout at the CI head SHA with tags, `setup-toolchain`, `next-version`, then an annotated tag, `gh release create --generate-notes`, and, when the App secrets are set, a `repository_dispatch` per consumer with `{repo, tag, sha, bump}`.
- `platform-ci` dogfoods it via `.github/workflows/release.yml` on `workflow_run` of its CI on `main`.

## Acceptance Criteria
```gherkin
Scenario: Conventional commits since the last tag determine the next release
  Given a provider repository tagged v0.2.0 followed by a feat commit and a docs commit
  When Dev runs `uv run platform-ci release next-version --json`
  Then the output reports current v0.2.0, next v0.3.0 and bump minor, and reports no release when only docs commits follow the tag
```

## Property Invariants
- `next_version(v, msgs)` is either `None` or strictly greater than `v`, and is `None` exactly when no message classifies.
- The bump equals the maximum classification across messages; commit order never matters.
- `parse_tag(format_tag(v, p), p) == v` for any version and prefix.

## Mutation Testing Scope
- `src/platform_ci/release/versioning.py`

## Definition of Done (Blackbox Frontdoor TDD)
1. CLI frontdoor, BDD and Hypothesis tests pass; `ruff`, `mypy`, `invariants --all`, `supply-chain` and `specops-guard --check-graph` pass.
2. Scoped `mutmut` on `versioning.py` reaches `>= 80%`.
3. `reusable-release.yml` passes the reusable-workflow contract tests (SHA pins, explicit permissions, no service names).
4. `docs/how-to/` gains a recipe for adopting the release and bump-pins workflows, including the GitHub App setup.
