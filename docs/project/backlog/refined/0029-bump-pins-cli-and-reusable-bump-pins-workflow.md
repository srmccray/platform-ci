---
id: '0029'
title: "Bump-pins CLI and reusable-bump-pins workflow"
status: Refined
created: 2026-12-24
target_bc: release
allows_dependencies: true
dependencies:
  - TASK-0027
  - TASK-0028
governing_adrs:
  - ADR-0014
  - ADR-0016
governing_prds:
  - PRD-0008
governing_stories:
  - US-0011
---

# TASK-0029: Bump-pins CLI and reusable-bump-pins workflow

## Summary
ADR-0016 clauses 2 and 3. A consumer receives `first-party-release` and calls `reusable-bump-pins.yml`. The workflow runs `platform-ci bump-pins`, relocks with the consumer's pinned toolchain, and keeps one `platform-pins/<provider>` PR up to date, with auto-merge for non-major bumps.

### Design
- `platform_ci.release.bump` (pure): `bump_text(text, repo, sha, tag)` rewrites 40-hex tokens only on lines that reference `repo` (`github.com/<repo>.git`, `uses: <repo>/...@`, `uses: <repo>@`), and sets `# <tag>` on `uses:` lines. It uses `core.pins` from TASK-0027, so every edit it makes satisfies the specops-guard exemption.
- Pin surface: `.github/workflows/*.y*ml`, `.github/actions/**/*.y*ml`, `actions/**/action.y*ml`, `**/package.json` (outside `node_modules`), `pyproject.toml` and `packages/*/pyproject.toml`, `Dockerfile*`.
- CLI: `bump-pins --repo owner/name --sha <40hex> --tag <tag> [--json]` validates inputs (repo `owner/name`, 40-hex SHA, `[A-Za-z0-9._-]+` tag), writes the files, and prints `changed_files` plus `node_dirs` and `python_changed` for relocking.
- `reusable-bump-pins.yml`: inputs `repo`, `tag`, `sha`, `bump`, `merge-method` (default `squash`); App secrets. Steps: app token, checkout, `setup-toolchain`, `bump-pins`, `uv lock` and `npm install --package-lock-only --ignore-scripts` as needed, force-push `platform-pins/<name>`, create or update the PR, and `gh pr merge --auto` unless `bump == major`.

## Acceptance Criteria
```gherkin
Scenario: A provider release rewrites only that provider's pins in a consumer
  Given a consumer pinning srmccray/platform-ci and srmccray/platform-cdk in workflows, package.json, pyproject.toml and a Dockerfile
  When Dev runs `uv run platform-ci bump-pins --repo srmccray/platform-cdk --sha <new-sha> --tag v0.3.0 --json`
  Then only the platform-cdk pins carry the new SHA, platform-ci pins are unchanged, and a second run reports no changes
```

## Property Invariants
- `bump_text` is idempotent, and leaves every line that doesn't reference `repo` byte-identical.
- For any input, the unified diff between `text` and `bump_text(text, ...)` passes `is_first_party_pin_bump` for the repo's owner.

## Mutation Testing Scope
- `src/platform_ci/release/bump.py`

## Definition of Done (Blackbox Frontdoor TDD)
1. CLI frontdoor, BDD and Hypothesis tests pass; `ruff`, `mypy`, `invariants --all`, `supply-chain` and `specops-guard --check-graph` pass.
2. Scoped `mutmut` on `bump.py` reaches `>= 80%`.
3. `reusable-bump-pins.yml` passes the reusable-workflow contract tests.
