Feature: AWS deployment preflight and lazy-boto3 IAM simulation

  Scenario: AWS preflight detects cdk diff replacements and simulates resource-scoped IAM
    Given a cdk diff file and parameterized stack, SSM, Lambda, ECR, and S3 prefixes
    When Ops runs `uv run platform-ci aws-preflight --check-diff-file <path> --fail-on-replacement` and `simulate_deploy_role()`
    Then destructive replacements exit 1, AWS::Lambda::Version is ignored, and every required action is simulated against its parameterized ARN
