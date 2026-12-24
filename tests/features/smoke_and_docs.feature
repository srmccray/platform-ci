Feature: Zero-dependency HTTP smoke checks, Lambda smoke, and static docs builder

  Scenario: Smoke checker, Lambda smoke verifier, and static docs builder run with pure stdlib
    Given a local HTTP test server, an API Gateway v2 handler module, and a docs/ Markdown tree
    When Ops runs `platform-ci smoke-check`, `platform-ci lambda-smoke`, and `platform-ci build-docs`
    Then all three commands exit 0 with structured outputs and compiled HTML pages
