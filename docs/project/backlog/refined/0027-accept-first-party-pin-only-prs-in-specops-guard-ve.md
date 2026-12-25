---
id: '0027'
title: "Accept first-party pin-only PRs in specops-guard verify-pr"
status: Refined
created: 2026-12-24
target_bc: specops_guard
allows_dependencies: true
dependencies:
  - TASK-0007
governing_adrs:
  - ADR-0014
  - ADR-0015
  - ADR-0016
governing_prds:
  - PRD-0008
governing_stories:
  - US-0011
---

# TASK-0027: Accept first-party pin-only PRs in specops-guard verify-pr

## Summary
ADR-0016 clause 4. Automated pin-bump PRs carry no `SpecOps-Task` trailer, so `specops-guard --verify-pr` rejects them today. Add a content-based exemption: a PR passes without a trailer when every changed line outside `uv.lock` and `package-lock.json` is a first-party pin line whose removed and added forms are equal once 40-char SHAs and a trailing `# <tag>` comment are masked.

### Design
- `platform_ci.core.pins` (pure, shared with TASK-0029): `references_owner(line, owners)` and `mask_pin_line(line)`, which replaces each 40-hex token with `<SHA>` and drops a trailing `# <tag>` comment.
- `platform_ci.specops_guard.pin_bump.is_first_party_pin_bump(diff_text, owners)` parses `git diff --unified=0` output. Per file (lockfiles skipped), the multiset of masked removed lines must equal the multiset of masked added lines, and every changed line must reference an owner. Added or deleted files, renames and binary diffs disqualify the PR.
- `evaluate_active_task_gate(..., diff_text="", first_party_owners=())` returns `[]` for trailer-less PRs that pass the check. With no owners configured, behavior is unchanged.
- Config: `[tool.platform_ci.specops_guard] first_party_owners = ["srmccray"]`. CLI: repeatable `--first-party-owner` overrides config.

## Acceptance Criteria
```gherkin
Scenario: First-party pin-only PRs pass the SpecOps gate without a trailer
  Given a consumer with first_party_owners = ["srmccray"] and a branch that only changes srmccray SHA pins, tag comments and lockfiles
  When Dev runs `uv run platform-ci specops-guard --verify-pr --base-ref main`
  Then the command exits 0, and exits 1 once the branch also changes any other line
```

## Property Invariants
- For any line, `mask_pin_line` is idempotent, and two lines that differ only in 40-hex tokens mask to the same string.
- For any diff built from pin-line SHA swaps on owner lines, `is_first_party_pin_bump` is `True`. Adding any non-owner `+` line makes it `False`.
- With `first_party_owners=()`, the gate's findings equal today's findings for any input.

## Mutation Testing Scope
- `src/platform_ci/core/pins.py`
- `src/platform_ci/specops_guard/pin_bump.py`

## Definition of Done (Blackbox Frontdoor TDD)
1. CLI frontdoor, BDD and Hypothesis tests pass (`uv run pytest`); `ruff`, `mypy`, `invariants --all`, `supply-chain` and `specops-guard --check-graph` pass.
2. Scoped `mutmut` on the two modules reaches `>= 80%` under `platform-ci mutation-gate`.
3. `docs/reference/cli.md` and `docs/reference/workflows-and-config.md` document `--first-party-owner` and `first_party_owners`.
