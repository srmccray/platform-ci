---
id: '0008'
title: "Bootstrap a polyrepo service and sync worktree-safe SpecOps git hooks"
status: Accepted
created: 2026-12-23
persona: "Dev"
target_bc: "scaffold"
feature: "FEAT-SCAF-08"
governing_prd: "PRD-0006"
scenarios:
  - "Bootstrap scaffolds supply-chain-compliant service CI and SpecOps files"
  - "Bootstrap --check and hooks install --check detect drift in repos and worktrees"
---

# US-0008 — Bootstrap a polyrepo service and sync worktree-safe SpecOps git hooks

## Governing PRD
- [`PRD-0006: Polyrepo Service Bootstrap and Ecosystem Docs`](../../product/accepted/prd-0006-polyrepo-service-bootstrap-and-ecosystem-docs.md)

## User Story

**As** Dev,
**I want** `uv run platform-ci bootstrap` and `uv run platform-ci hooks install`,
**So that** spinning up Project #3 or maintaining SpecOps hooks across `.worktrees/<task-id>` sandboxes produces deterministic, ADR-0014 compliant scaffolding with drift detection.

## Acceptance Criteria

```gherkin
Scenario: Bootstrap scaffolds supply-chain-compliant service CI and SpecOps files
  Given an empty or target repository directory and a 40-char platform-ci SHA
  When Dev runs `uv run platform-ci bootstrap --dir <tmp> --ci-sha <40-char-sha>`
  Then the command exits 0 creating dependabot.yml, thin caller workflows, hooks, AGENTS.md invariants, and Dockerfile, and `uv run platform-ci supply-chain` passes on <tmp>
```

```gherkin
Scenario: Bootstrap --check and hooks install --check detect drift in repos and worktrees
  Given a bootstrapped repository or git worktree whose hooks or template files match or drift from expected templates
  When Dev runs `uv run platform-ci bootstrap --check` and `uv run platform-ci hooks install --repo <dir> --check`
  Then both commands exit 0 when synchronized and exit 1 when any file or hook is missing or out of sync
```
