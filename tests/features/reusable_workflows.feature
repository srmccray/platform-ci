Feature: Reusable serverless deploy, mutation, canary, pages, and dependency-audit workflows

  Scenario: Reusable workflows satisfy supply-chain pinning and workflow_call contracts
    Given the five reusable-*.yml workflows under .github/workflows/
    When Ops runs `uv run platform-ci supply-chain` and YAML contract tests
    Then all workflows pass with zero hardcoded service names and 100% immutable pins
