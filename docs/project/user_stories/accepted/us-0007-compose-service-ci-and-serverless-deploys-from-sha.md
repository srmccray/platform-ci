---
id: '0007'
title: "Compose service CI and serverless deploys from SHA-pinned actions and reusable workflows"
status: Accepted
created: 2026-12-23
persona: "Ops"
target_bc: "cli"
feature: "FEAT-WORK-07"
governing_prd: "PRD-0005"
scenarios:
  - "Composite actions and reusable workflows pass supply-chain SHA and digest pinning"
  - "Reusable workflow contracts expose documented parameterized inputs and secrets"
---

# US-0007 — Compose service CI and serverless deploys from SHA-pinned actions and reusable workflows

## Governing PRD
- [`PRD-0005: Reusable GitHub Workflows and Composite Actions`](../../product/accepted/prd-0005-reusable-github-workflows-and-composite-actions.md)

## User Story

**As** Ops,
**I want** top-level composite actions (`actions/*`) and reusable workflows (`.github/workflows/reusable-*.yml`),
**So that** `identity-service`, `movie-ranking-v2`, `platform-cdk`, and Project #3 consume thin, SHA-pinned CI/CD callers without duplicating 300-line deploy pipelines.

## Acceptance Criteria

```gherkin
Scenario: Composite actions and reusable workflows pass supply-chain SHA and digest pinning
  Given actions/setup-toolchain, actions/verify-lambda-container, actions/verify-cdk, and .github/workflows/reusable-*.yml
  When Ops runs `uv run platform-ci supply-chain`
  Then the command exits 0 with zero unpinned Actions, zero floating containers, and zero bare uvx calls
```

```gherkin
Scenario: Reusable workflow contracts expose documented parameterized inputs and secrets
  Given reusable-deploy-serverless.yml, reusable-mutation.yml, reusable-canary.yml, reusable-deploy-pages.yml, and reusable-dependency-audit.yml
  When structural YAML contract tests inspect workflow_call inputs, secrets, and permissions
  Then all required parameterization inputs and rollback/scan steps are present without hardcoded service names
```
