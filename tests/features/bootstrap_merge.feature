Feature: Bootstrap merges consumer custom invariants and skips scripts/hooks copies (TASK-0023)

  Scenario: bootstrap preserves consumer custom invariants
    Given a consumer AGENTS.md whose CUSTOM INVARIANTS block holds consumer rules 4 through 9
    When Dev runs platform-ci bootstrap without --force
    Then every consumer rule is still present and the platform-ci rules appear once, repo-qualified
    And a second run reports no AGENTS.md drift

  Scenario: bootstrap no longer scaffolds hook script copies
    Given a consumer that installs hooks with platform-ci hooks install
    When Dev runs platform-ci bootstrap --check
    Then scripts/hooks/* is not reported as drift
