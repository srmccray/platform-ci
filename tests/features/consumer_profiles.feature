Feature: Consumer profile parity and hardened CLI gates

  Scenario: Hardened platform-ci CLI passes full movie-ranking-v2 consumer profile parity checks
    Given a repository configured with the movie-ranking-v2 [tool.platform_ci] profile and concrete AWS deploy role ARNs
    When Dev runs invariants, supply-chain, specops-guard, aws-preflight, lambda-smoke, build-docs, and hooks install
    Then all checks exit 0 and detect any workflow SHA drift or non-Refined task trailer

  Scenario: Hardened platform-ci CLI passes identity-service UV-workspace, virtual-link, and shell-hook checks
    Given a repository configured with the identity-service [tool.platform_ci] profile and local workspace Dockerfile
    When Dev runs invariants, supply-chain, specops-guard, aws-preflight, and pre-commit shell syntax checks
    Then identity-service checks exit 0 and reject un-hashed PyPI installs or invalid shell syntax
