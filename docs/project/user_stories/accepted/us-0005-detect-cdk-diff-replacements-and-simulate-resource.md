---
id: '0005'
title: "Detect cdk diff replacements and simulate resource-scoped deploy IAM"
status: Accepted
created: 2026-12-23
persona: "Ops"
target_bc: "aws_preflight"
feature: "FEAT-AWSP-05"
governing_prd: "PRD-0004"
scenarios:
  - "CDK diff replacement detector flags destructive changes while ignoring Lambda versions"
  - "Resource-scoped IAM simulation evaluates parameterized ARNs without requiring boto3 at import time"
---

# US-0005 — Detect cdk diff replacements and simulate resource-scoped deploy IAM

## Governing PRD
- [`PRD-0004: AWS IAM Simulation and CDK Diff Preflight CLI`](../../product/accepted/prd-0004-aws-iam-simulation-and-cdk-diff-preflight-cli.md)

## User Story

**As** Ops,
**I want** `uv run platform-ci aws-preflight` to scan `cdk diff` output and simulate resource-scoped IAM permissions with parameterized stack/function/repo/bucket names,
**So that** destructive CloudFormation replacements and missing deploy permissions are caught on PRs while keeping `platform-ci` pure stdlib when AWS simulation is not invoked.

## Acceptance Criteria

```gherkin
Scenario: CDK diff replacement detector flags destructive changes while ignoring Lambda versions
  Given a cdk diff text file containing requires replacement or [-] AWS:: resource deletions alongside AWS::Lambda::Version changes
  When Ops runs `uv run platform-ci aws-preflight --check-diff-file <path> --fail-on-replacement`
  Then the command exits 1 listing non-version replacement findings, and exits 0 when only safe changes or AWS::Lambda::Version appear
```

```gherkin
Scenario: Resource-scoped IAM simulation evaluates parameterized ARNs without requiring boto3 at import time
  Given parameterized stack, SSM, Lambda, ECR, and S3 prefixes and an injected IAM simulator client
  When Ops runs resource-scoped deploy role simulation
  Then every required deploy action is simulated against its parameterized target ARN and any non-allowed decision marks compliant false, while non-AWS CLI commands run with boto3 absent
```
