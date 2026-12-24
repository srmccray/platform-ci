Feature: SHA-pinned composite actions and dogfooded platform-ci workflows

  Scenario: Composite actions and dogfooded workflows pass supply-chain and schema tests
    Given actions/setup-toolchain, actions/verify-lambda-container, actions/verify-cdk, and updated .github/workflows/
    When Ops runs `uv run platform-ci supply-chain` and YAML contract tests
    Then all checks exit 0 with 100% 40-char Action SHAs and @sha256: digests
