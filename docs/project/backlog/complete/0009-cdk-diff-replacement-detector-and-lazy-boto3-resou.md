---
id: 0009
title: CDK diff replacement detector and lazy-boto3 resource-scoped IAM simulator
status: Complete
prs:
  - "#9"
governing_adrs:
- ADR-0003
- ADR-0004
- ADR-0006
- ADR-0009
- ADR-0013
governing_prds:
- PRD-0004
governing_stories:
- US-0005
target_bc: aws_preflight
---

# TASK-0009: CDK diff replacement detector and lazy-boto3 resource-scoped IAM simulator

## Summary
Implement parameterized `cdk diff` replacement detection (`requires replacement`, `[-] AWS::`, `destroy and recreate`, ignoring `AWS::Lambda::Version`), resource-scoped `iam:SimulatePrincipalPolicy` evaluation (`default_action_resources` parameterized by `stack_prefix`, `ssm_prefix`, `function_name`, `ecr_repo_name`, `bucket_prefix` or `[tool.platform_ci.aws]`), lazy `boto3` import only during live simulation, and `platform_ci.aws_preflight.cli:register_cli` exposing `uv run platform-ci aws-preflight`. Keep all files strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `uv run platform-ci aws-preflight --check-diff-file <path> --fail-on-replacement` exits `1` on replacement/deletion patterns and `0` when absent or only `AWS::Lambda::Version` appears.
2. `simulate_deploy_role()` with an injected mock `IamSimulatorClient` maps every required deploy action to its parameterized ARN and returns `compliant=False` on any non-`allowed` decision.
3. Importing `platform_ci.aws_preflight` and running `--check-diff-file` succeeds without `boto3` installed.

## Acceptance Criteria

```gherkin
Scenario: AWS preflight detects cdk diff replacements and simulates resource-scoped IAM
  Given a cdk diff file and parameterized stack, SSM, Lambda, ECR, and S3 prefixes
  When Ops runs `uv run platform-ci aws-preflight --check-diff-file <path> --fail-on-replacement` and `simulate_deploy_role()`
  Then destructive replacements exit 1, AWS::Lambda::Version is ignored, and every required action is simulated against its parameterized ARN
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `evaluate_simulation_results` and `detect_cdk_diff_replacements` classify arbitrary action decision maps and diff lines without false positives on `AWS::Lambda::Version`.

## Mutation Testing Scope
- `src/platform_ci/aws_preflight/iam_and_diff.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/aws_preflight/`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
