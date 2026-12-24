Feature: Diataxis documentation, CLI reference, and migration guides

  Scenario: Diataxis documentation builds cleanly with complete CLI and migration coverage
    Given updated CLI reference, bootstrap how-to, and polyrepo migration docs
    When Dev runs `uv run spec-ops docs build` and `uv run platform-ci build-docs --out site`
    Then both commands exit 0 with zero broken relative Markdown links
