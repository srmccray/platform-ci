---
id: '0004'
title: "Enforce SpecOps graph integrity active task provenance mutation score and branch protection"
status: Accepted
created: 2026-12-23
persona: "Robin"
target_bc: "specops_guard"
feature: "FEAT-SPEC-04"
governing_prd: "PRD-0003"
scenarios:
  - "SpecOps graph and active Refined task provenance pass on valid PRs"
  - "Non-docs PR without an active Refined SpecOps-Task trailer fails"
  - "Mutation gate and branch protection verifier enforce thresholds"
---

# US-0004 — Enforce SpecOps graph integrity active task provenance mutation score and branch protection

## Governing PRD
- [`PRD-0003: Mechanical SpecOps Lifecycle and Mutation Gates`](../../product/accepted/prd-0003-mechanical-specops-lifecycle-and-mutation-gates.md)

## User Story

**As** Robin,
**I want** `platform-ci specops-guard`, `platform-ci mutation-gate`, and `platform-ci branch-protection`,
**So that** PMaC graph integrity, active `Refined` task provenance on non-docs PRs, `>= 80%` mutation kill scores, and GitHub branch protection rules are enforced mechanically.

## Acceptance Criteria

```gherkin
Scenario: SpecOps graph and active Refined task provenance pass on valid PRs
  Given a repository with complete Persona -> PRD -> Story -> Task -> ADR links and either docs-only changes or a SpecOps-Task trailer referencing a Refined task
  When Robin runs `uv run platform-ci specops-guard --check-graph --verify-pr --base-ref origin/main`
  Then the command exits 0
```

```gherkin
Scenario: Non-docs PR without an active Refined SpecOps-Task trailer fails
  Given a branch with non-docs file changes lacking a SpecOps-Task trailer or citing a non-Refined task
  When Robin runs `uv run platform-ci specops-guard --verify-pr --base-ref origin/main`
  Then the command exits 1 explaining the SpecOps lifecycle violation
```

```gherkin
Scenario: Mutation gate and branch protection verifier enforce thresholds
  Given a mutmut results file with scored mutants and a GitHub branch protection payload
  When Robin runs `uv run platform-ci mutation-gate --min-score 80 --require-mutants` and `uv run platform-ci branch-protection --check`
  Then mutation-gate exits 0 only when (killed + timeout) / total_scored >= 80% with total_scored > 0, and branch-protection exits 0 only when all required status checks are enforced
```
