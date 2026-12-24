Feature: Hooks compatible with spec-ops worktree finish (TASK-0021)

  Scenario: commit-msg gate accepts the integration commit that completes its task
    Given a repository whose HEAD has TASK-0001 in backlog/refined/ with status Refined
    And a staged change that moves TASK-0001 to backlog/complete/ with a non-docs file
    When a commit message with "SpecOps-Task: TASK-0001" is verified with --verify-commit-msg
    Then specops-guard passes, and the same message naming a task absent from refined/ at HEAD fails

  Scenario: pre-push hook commands are configurable per repository
    Given pyproject.toml with [tool.platform_ci.hooks] pre_push = ["npm test"]
    When Dev runs `platform-ci hooks install`
    Then the pre-push hook runs exactly the configured commands and `hooks install --check` passes
