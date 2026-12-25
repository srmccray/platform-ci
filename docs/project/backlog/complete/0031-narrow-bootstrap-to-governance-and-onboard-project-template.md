---
id: '0031'
title: "Narrow bootstrap to governance workflows and onboard project-template"
status: Complete
prs: ["#8"]
created: 2026-12-24
target_bc: scaffold
allows_dependencies: false
dependencies:
  - TASK-0029
governing_adrs:
  - ADR-0017
  - ADR-0016
governing_prds:
  - PRD-0008
  - PRD-0006
governing_stories:
  - US-0011
  - US-0008
---

# TASK-0031: Narrow bootstrap to governance workflows and onboard `project-template`

## Summary
Per `ADR-0017`, `srmccray/project-template` is the canonical starter for full-stack serverless services (replacing `platform-ci bootstrap`'s stale `ci.yml`, `deploy.yml`, `canary.yml`, and single-stage `Dockerfile` string templates).

Changes:
1. Narrow `src/platform_ci/scaffold/bootstrap.py` to emit the 6 repo-agnostic governance files (`.github/dependabot.yml`, `.github/workflows/bump-pins.yml`, `update-pin-prs.yml`, `mutation.yml`, `deploy-pages.yml`, `dependency-audit.yml`) + `AGENTS.md` (with `ADR-0013`–`ADR-0016` custom invariants). Retain `--stack-name` as an optional no-op flag for CLI backwards compatibility.
2. Make `reusable-bump-pins.yml` and `reusable-update-pin-prs.yml` treat `client-id` and `private-key` as optional (`required: false`), exiting `0` with `::warning::` when unset.
3. Make `reusable-release.yml` omit the `repositories:` filter on `actions/create-github-app-token` and warn instead of failing on a single consumer dispatch error.
4. Register `"srmccray/project-template"` in `[tool.platform_ci.release].consumers` in `pyproject.toml`.
5. Update `README.md`, `docs/how-to/agent-new-project-onboarding.md`, and `docs/how-to/bootstrap-project.md`.

## Acceptance Criteria
```gherkin
Scenario: Narrowed bootstrap generates governance workflows and passes supply-chain
  Given an empty repository or git worktree and a 40-char platform-ci SHA
  When Dev runs `platform-ci bootstrap --dir <tmp> --ci-sha <40-sha>` and `platform-ci hooks install --repo <tmp> --check`
  Then only the 6 governance files plus AGENTS.md are written, hooks pass --check, and `platform-ci supply-chain` exits 0

Scenario: Reusable pin workflows handle missing App secrets gracefully
  Given reusable-bump-pins.yml, reusable-update-pin-prs.yml, and reusable-release.yml
  When inspected by workflow contract tests
  Then client-id and private-key are optional on bump-pins and update-pin-prs with HAS_APP guards
  And reusable-release.yml tolerates per-consumer dispatch failures without aborting sibling consumers
```

## Property Invariants
- `validate_ci_sha` accepts 40-char lowercase hex SHAs and rejects any other length or non-hex input.
- `merge_agents_custom_invariants` is idempotent and preserves consumer-defined invariants outside `<!-- platform-ci:begin --> ... <!-- platform-ci:end -->`.

## Mutation Testing Scope
- `src/platform_ci/scaffold/bootstrap.py` (>=80% kill score under `mutmut`).

## Definition of Done
1. `uv lock --check`, `uv run spec-ops health`, `uv run ruff check src tests`, `uv run mypy src`, `uv run pytest`, `uv run mutmut run` (>=80%), `uv run platform-ci invariants --all`, `supply-chain`, and `specops-guard --check-graph` all pass.
2. `uv run platform-ci release next-version --json` reports `v0.5.0` (`minor`) on the implementation PR.
