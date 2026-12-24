Feature: Worktree-safe git hook installer and polyrepo service bootstrap CLI

  Scenario: Bootstrap and worktree-safe hooks installer generate and verify compliant files
    Given a target repository or git worktree and a 40-char platform-ci SHA
    When Dev runs `platform-ci bootstrap --dir <tmp> --ci-sha <40-sha>` and `platform-ci hooks install --repo <tmp> --check`
    Then all files are created cleanly, hooks pass --check in worktrees, and `platform-ci supply-chain` exits 0
