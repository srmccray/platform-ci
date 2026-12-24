---
id: '0003'
title: Mechanical SpecOps Lifecycle and Mutation Gates
status: Accepted
created: 2026-12-21
target_persona: Robin
component: specops_guard
---

# PRD-0003 — Mechanical SpecOps Lifecycle and Mutation Gates

## Who this is for

- **Robin**: Guarantees bidirectional PMaC graph integrity, active `Refined` task provenance on every non-docs PR, `>= 80%` mutation kill scores, and GitHub branch protection enforcement.

## What the person cannot do today

- `specops_guard.py` currently only exists in `movie-ranking-v2`, `check_mutation_score.py` is duplicated verbatim in both repos, and `verify_branch_protection.py` is duplicated across repos.

## What good looks like

1. `uv run platform-ci specops-guard --check-graph` verifies Persona -> PRD -> User Story (with executable ```` ```gherkin ```` `Scenario:`) -> Backlog Task -> ADR completeness, zero orphan stories, and `prs: ['#N']` on `complete/` tasks.
2. `uv run platform-ci specops-guard --verify-commit-msg <file>` and `--verify-pr --base-ref origin/main` enforce a `SpecOps-Task: TASK-XXXX` trailer referencing an active `status: Refined` task in `docs/project/backlog/refined/` whenever non-`docs/` files change.
3. `uv run platform-ci mutation-gate --results-file <path> --min-score 80 --require-mutants` parses `mutmut results` output (counting `timeout` as killed) and emits structured text or `--json` reports.
4. `uv run platform-ci branch-protection` verifies required GitHub status checks and PR review rules via the GitHub API.

## What this does not do

- Auto-create or auto-promote backlog tasks during PR verification.

## Checkable Outcomes

1. `uv run platform-ci specops-guard --verify-pr` exits `0` when all changed files are under `docs/` or when commits carry a `SpecOps-Task:` trailer pointing to a `Refined` task, and exits `1` otherwise.
2. `uv run platform-ci mutation-gate` exits `0` when `(killed + timeout) / (killed + timeout + survived) * 100 >= 80.0` (with `total_scored > 0` under `--require-mutants`) and exits `1` otherwise.
3. Hypothesis `@given(...)` property tests verify frontmatter parsing, task ID normalization, and `mutmut` score calculations across randomized inputs.

## Linked User Stories

- [`US-0004`: Enforce SpecOps graph integrity active task provenance mutation score and branch protection](../../user_stories/accepted/us-0004-enforce-specops-graph-integrity-active-task-proven.md)

## Implementing Backlog Tasks

- [`TASK-0007`: Bidirectional SpecOps graph verifier and active Refined SpecOps-Task gate](../../backlog/complete/0007-bidirectional-specops-graph-verifier-and-active-re.md)
- [`TASK-0008`: Mutmut score parser gate parameterized branch protection and specops_guard CLI](../../backlog/complete/0008-mutmut-score-parser-gate-parameterized-branch-prot.md)
- [`TASK-0015`: Harden CLI AWS IAM ARNs specops-guard commit gate hooks and supply-chain sync for consumer cutover](../../backlog/complete/0015-harden-cli-aws-iam-arns-specops-commit-gate-hooks-.md)
- [`TASK-0018`: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity](../../backlog/complete/0018-harden-cli-hooks-and-workflows-for-uv-workspace-po.md)
