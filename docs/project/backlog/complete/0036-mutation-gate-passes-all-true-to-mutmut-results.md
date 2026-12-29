---
id: '0036'
title: Pass --all true when mutation-gate invokes mutmut results
status: Complete
prs:
  - "#14"
dependencies:
  - TASK-0008
governing_adrs:
  - ADR-0003
  - ADR-0009
governing_prds:
  - PRD-0003
governing_stories:
  - US-0004
target_bc: specops_guard
---

# TASK-0036: Pass --all true when mutation-gate invokes mutmut results

## Summary
In `mutmut` 3.x, `uv run mutmut results` without `--all true` omits killed mutants from output, causing `platform-ci mutation-gate` without `--results-file` to undercount `effective_killed`. Pass `["uv", "run", "mutmut", "results", "--all", "true"]` so local `mutation-gate` matches CI's `reusable-mutation.yml`.

## Acceptance Criteria
```gherkin
Scenario: Local mutation-gate counts killed mutants in mutmut 3.x
  Given mutmut results --all true emits killed and survived lines
  When platform-ci mutation-gate runs without --results-file
  Then it invokes uv run mutmut results --all true and evaluates the full kill score
```

## Verification Scope
- Frontdoor CLI test verifying `mutation-gate` passes `--all true` to `subprocess.run`.
- `uv run spec-ops health && uv run ruff check src tests && uv run mypy src && uv run pytest`.
