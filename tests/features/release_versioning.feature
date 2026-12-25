Feature: Conventional-commit release versioning

  Scenario: Conventional commits since the last tag determine the next release
    Given a provider repository tagged v0.2.0 followed by a feat commit and a docs commit
    When Dev runs `uv run platform-ci release next-version --json`
    Then the output reports current v0.2.0, next v0.3.0 and bump minor, and reports no release when only docs commits follow the tag
