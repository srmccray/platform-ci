Feature: Dependency audit computes 7-day UTC cooldown cutoff and enforces minimum cooldown
  As Robin
  I want to run `uv run platform-ci dependency-audit --cooldown-days 7`
  So that dependency refreshes respect the >=7 day release-age cooldown without mutating lockfiles

  Scenario: Dependency audit computes 7-day UTC cooldown cutoff and enforces minimum cooldown
    Given a repository with uv.lock and configured node_dirs
    When Robin runs `uv run platform-ci dependency-audit --cooldown-days 7 --json`
    Then the CLI exits 0 with UTC cutoff_iso and exits 1 if --cooldown-days 3 is passed without --allow-emergency-cve
