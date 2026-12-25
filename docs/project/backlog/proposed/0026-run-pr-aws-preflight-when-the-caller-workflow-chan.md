---
id: '0026'
title: "Run pr-aws-preflight when the caller workflow changes, not only infra-dir"
status: Proposed
created: 2026-12-24
target_bc: aws_preflight
dependencies:
  - TASK-0024
governing_adrs:
  - ADR-0014
governing_prds:
  - PRD-0004
governing_stories:
  - US-0005
---

# TASK-0026: Run pr-aws-preflight when the caller workflow changes, not only infra-dir

## Summary
Found while consumers adopted TASK-0024 (movie-ranking-v2 #179, identity-service #59). The `infra_filter` `paths-filter` in `reusable-deploy-serverless.yml` matches only `${{ inputs.infra-dir }}/**`. A pin bump changes only `.github/workflows/*.yml`, which is exactly the PR that changes the preflight logic, so it reports `pr-aws-preflight` as passed while skipping the cdk diff and IAM simulation. Both consumers had to verify the new step by hand against the live stack.

Proposed fix: add `.github/workflows/**` (or a `preflight-paths` input defaulting to the infra dir plus `.github/workflows/**`) to the filter, so a pin or caller change runs the real diff. Optionally print a `::notice::` when the steps are skipped, so a skipped green check is visible.

## Acceptance Criteria (draft, refine before scheduling)
```gherkin
Scenario: A workflow-only change runs the real PR preflight
  Given a consumer PR that changes only .github/workflows/deploy.yml
  When deploy / pr-aws-preflight runs with a configured preflight role
  Then the cdk diff and aws-preflight steps run, and the log contains a "Stack <stack-name>" section
```
