Feature: Generated hooks clear inherited git variables (TASK-0022)

  Scenario: Pre-push commands cannot reach the host repository through inherited GIT_DIR
    Given a consumer repository with platform-ci hooks installed and a pre_push command that runs git init and git -C <tmp> config in a temp directory
    When the developer pushes from a linked worktree
    Then the pre_push command operates only on its temp repository
    And the consumer's .git/config and branch list are unchanged

  Scenario: commit-msg still sees the index of git commit -a after clearing variables
    Given a consumer repository with the platform-ci commit-msg hook installed and a Refined task at HEAD
    When the developer runs git commit -a on a docs-only change without a SpecOps-Task trailer
    Then the commit-msg gate judges the staged docs-only change and accepts the commit
