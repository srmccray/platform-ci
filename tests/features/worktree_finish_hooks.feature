Feature: Managed pre-commit hook on spec-ops worktree finish (TASK-0025)

  Scenario: spec-ops worktree finish integrates with current managed hooks
    Given a consumer with platform-ci hooks installed and require_prs_on_complete = true
    When Dev runs uv run spec-ops worktree finish --task-id TASK-XXXX
    Then the squash commit on main passes pre-commit and commit-msg
    And specops-guard --check-graph in CI still requires prs metadata on complete tasks
