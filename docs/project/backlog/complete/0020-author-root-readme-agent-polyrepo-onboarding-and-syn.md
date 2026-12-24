---
id: '0020'
title: Author root README, AI agent polyrepo onboarding playbook, and drift-checked technical reference docs
status: Complete
prs:
  - "commit:078680a"
created: 2026-12-23
target_bc: scaffold
dependencies:
  - TASK-0014
  - TASK-0019
governing_adrs:
  - ADR-0001
  - ADR-0002
  - ADR-0003
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0006
governing_stories:
  - US-0008
  - US-0010
---

# TASK-0020: Author root README, AI agent polyrepo onboarding playbook, and drift-checked technical reference docs

## Summary
Author comprehensive repository and Diataxis documentation for `platform-ci` tailored for polyrepo consumers and autonomous AI coding agents spinning up new services (`Project #3+`):
1. Create root `README.md` with polyrepo topology diagram, 5-step agent fast-path, hard invariants (`ADR-0013`–`ADR-0015`), and Diataxis navigation.
2. Create `docs/how-to/agent-new-project-onboarding.md` and update `docs/index.md`, `docs/how-to/bootstrap-project.md`, `docs/how-to/migrate-existing-polyrepo-service.md`, `docs/explanation/project-management-as-code.md`, and `docs/contributing.md`.
3. Synchronize `docs/reference/cli.md` and `docs/reference/workflows-and-config.md` 1:1 with `platform-ci --help`, `PlatformCiConfig` dataclasses, `actions/*/action.yml`, and `.github/workflows/reusable-*.yml`.
4. Add BDD and contract tests in `tests/features/diataxis_docs.feature` and `tests/test_diataxis_docs.py` verifying zero flag/field/input drift and zero broken links.

## Acceptance Criteria

```gherkin
Scenario: Polyrepo agent onboarding docs and technical references stay 100% synchronized with CLI, config, actions, and workflows
  Given root README.md, agent onboarding playbook, CLI reference, and workflows-and-config reference
  When Robin verifies CLI help flags, PlatformCiConfig dataclass fields, composite action inputs, reusable workflow inputs, and Markdown links
  Then every CLI flag, config field, action input, and workflow input is documented with zero stale flags or broken links
```

## Hypothesis Invariant Properties
- `@given(...)`: Existing `tests/test_diataxis_docs.py` property test verifies Diataxis quadrant link rewriting.

## Mutation Testing Scope
- `tests/test_diataxis_docs.py` contract assertions covering CLI flags, config dataclasses, actions, workflows, and Markdown links.

## Definition of Done
1. All documentation files remain strictly `<400` lines (`<500` hard limit).
2. `uv run pytest`, `uv run platform-ci invariants --all`, `uv run platform-ci supply-chain`, `uv run platform-ci specops-guard --check-graph`, `uv run spec-ops health --architecture --security`, `uv run spec-ops schema check`, `uv run spec-ops trace --verify`, and `uv run spec-ops docs build` pass cleanly.
