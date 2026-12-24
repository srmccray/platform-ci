Feature: Supply-chain CLI enforces Node Git-SHA pins, cross-file SHA sync, zero-uvx, and zero-CDN
  As Robin
  I want to run `uv run platform-ci supply-chain`
  So that Node pins, git+https Git-SHA dependencies, cross-file SHA parity, uvx, and CDN rules are enforced

  Scenario: Supply-chain CLI enforces Node Git-SHA pins, cross-file SHA sync, zero-uvx, and zero-CDN
    Given a repository with node_dirs containing git+https://...#<40-char-sha>, .npmrc guards, package-lock.json, and matching git_sha_packages SHAs
    When Robin runs `uv run platform-ci supply-chain`
    Then the command exits 0, and exits 1 if any SHA drifts, bare uvx appears, or an external CDN tag is present
