Feature: GitHub Actions SHA, container digest, and Dockerfile wheel-hash verification
  As Robin
  I want Actions SHAs across .github/ and actions/, container @sha256: digests, and wheel hashes verified
  So that floating tags and unhashed wheels cannot enter CI or container builds

  Scenario: Actions SHA and container digest checks reject mutable tags and unhashed wheels
    Given a repository with a mutable Action tag in actions/ or .github/workflows/, a Dockerfile without @sha256:, or a --no-hashes wheel install
    When Robin runs the supply-chain Actions and container verifiers
    Then violations are reported with file paths and line numbers
