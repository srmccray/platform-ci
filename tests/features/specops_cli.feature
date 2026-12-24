Feature: Mutation gate, branch protection, and specops_guard CLI

  Scenario: Mutation gate and branch protection CLI enforce thresholds
    Given a mutmut results file and a branch protection API payload
    When Robin runs `uv run platform-ci mutation-gate --min-score 80 --require-mutants` and `uv run platform-ci branch-protection --check`
    Then both commands exit 0 when thresholds are met and exit 1 on insufficient kill score or missing required checks
