Feature: First-party pin bumps in consumer repositories

  Scenario: A provider release rewrites only that provider's pins in a consumer
    Given a consumer pinning srmccray/platform-ci and srmccray/platform-cdk in workflows, package.json, pyproject.toml and a Dockerfile
    When Dev runs `uv run platform-ci bump-pins --repo srmccray/platform-cdk --sha <new-sha> --tag v0.3.0 --json`
    Then only the platform-cdk pins carry the new SHA, platform-ci pins are unchanged, and a second run reports no changes
