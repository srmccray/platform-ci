Feature: First-party pin-only PRs and the SpecOps PR gate

  Scenario: First-party pin-only PRs pass the SpecOps gate without a trailer
    Given a consumer with first_party_owners = ["srmccray"] and a branch that only changes srmccray SHA pins, tag comments and lockfiles
    When Dev runs `uv run platform-ci specops-guard --verify-pr --base-ref main`
    Then the command exits 0, and exits 1 once the branch also changes any other line
