---
id: '0004'
title: AWS IAM Simulation and CDK Diff Preflight CLI
status: Accepted
created: 2026-12-21
target_persona: Ops
component: aws_preflight
---

# PRD-0004 — AWS IAM Simulation and CDK Diff Preflight CLI

## Who this is for

- **Ops**: Validates that `AWS_DEPLOY_ROLE_ARN` retains all required deployment permissions and that `cdk diff` introduces zero unintended CloudFormation resource replacements before merging PRs.

## What the person cannot do today

- `movie-ranking-v2/scripts/simulate_deploy_iam.py` hardcodes `MovieRankingV2Stack` and `movie-ranking-v2-api` inside `default_action_resources()`, while `identity-service/scripts/simulate_deploy_iam.py` lacks resource-scoped ARN mapping and S3 deploy actions.

## What good looks like

1. `uv run platform-ci aws-preflight` accepts `--check-diff-file <path>`, `--fail-on-replacement`, `--role-arn <arn>`, `--region <region>`, and parameterized resource naming (`--stack-prefix`, `--ssm-prefix`, `--function-name`, `--ecr-repo-name`, `--bucket-prefix` or `[tool.platform_ci.aws]` defaults).
2. Resource-scoped `iam:SimulatePrincipalPolicy` evaluates `cloudformation:DescribeStacks`, `ssm:GetParameter*`, `lambda` code/version/alias actions, `cloudfront:CreateInvalidation`, `ecr` push/policy actions, `s3` bucket/object sync actions, and `sts:AssumeRole` on `cdk-*` deploy roles.
3. Replacement detection scans `cdk diff` output for `requires replacement`, `[-] ... AWS::`, and `destroy and recreate`, reporting structured findings in text or `--json`.

## What this does not do

- Mutate AWS IAM policies, CloudFormation stacks, or live infrastructure.

## Checkable Outcomes

1. `uv run platform-ci aws-preflight --check-diff-file <file> --fail-on-replacement` exits `1` when replacement/deletion patterns appear and `0` when absent.
2. `simulate_deploy_role()` with an injected mock `IamSimulatorClient` maps every required action to its parameterized target ARN and returns `compliant: false` if any action evaluates to non-`allowed`.
3. Running `platform-ci --version` or non-AWS subcommands succeeds with `boto3` absent (pure stdlib core); `boto3` is imported lazily only when live IAM simulation runs.

## Linked User Stories

- [`US-0005`: Detect cdk diff replacements and simulate resource-scoped deploy IAM](../../user_stories/accepted/us-0005-detect-cdk-diff-replacements-and-simulate-resource.md)

## Implementing Backlog Tasks

- [`TASK-0009`: CDK diff replacement detector and lazy-boto3 resource-scoped IAM simulator](../../backlog/complete/0009-cdk-diff-replacement-detector-and-lazy-boto3-resou.md)
- [`TASK-0015`: Harden CLI AWS IAM ARNs specops-guard commit gate hooks and supply-chain sync for consumer cutover](../../backlog/complete/0015-harden-cli-aws-iam-arns-specops-commit-gate-hooks-.md)
- [`TASK-0018`: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity](../../backlog/complete/0018-harden-cli-hooks-and-workflows-for-uv-workspace-po.md)
