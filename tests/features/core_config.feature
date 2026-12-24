Feature: Core config loader and dynamic CLI plugin discovery
  As Dev
  I want PlatformCiConfig and CheckReport models with pure stdlib CLI dispatch
  So that bounded contexts plug in cleanly without boto3 or cross-context coupling

  Scenario: Core config loader and dynamic CLI plugin discovery initialize cleanly
    Given a repository with a pyproject.toml defining [tool.platform_ci] overrides
    When Dev runs `uv run platform-ci --version` and loads PlatformCiConfig
    Then the CLI exits 0 without importing boto3 and PlatformCiConfig reflects the configured overrides
