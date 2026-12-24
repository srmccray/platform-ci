Feature: Unified invariants CLI enforces PMaC, link, CSS, and secret rules
  As Robin
  I want to run `uv run platform-ci invariants --all`
  So that duplicate IDs, registry drift, broken links, undefined CSS tokens, and leaked secrets fail fast

  Scenario: Unified invariants CLI enforces PMaC, link, CSS, and secret rules
    Given a repository with broken Markdown links, undefined CSS var(--token), unindexed PRIORITY.md tasks, or leaked secret patterns
    When Robin runs `uv run platform-ci invariants --all`
    Then the CLI exits 1 reporting every violation and exits 0 once all issues are resolved
