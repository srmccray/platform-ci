Feature: Diataxis documentation, CLI reference, and migration guides

  Scenario: Diataxis documentation builds cleanly with complete CLI and migration coverage
    Given updated CLI reference, bootstrap how-to, and polyrepo migration docs
    When Dev runs `uv run spec-ops docs build` and `uv run platform-ci build-docs --out site`
    Then both commands exit 0 with zero broken relative Markdown links

  Scenario: Polyrepo agent onboarding docs and technical references stay 100% synchronized with CLI, config, actions, and workflows
    Given root README.md, agent onboarding playbook, CLI reference, and workflows-and-config reference
    When Robin verifies CLI help flags, PlatformCiConfig dataclass fields, composite action inputs, reusable workflow inputs, and Markdown links
    Then every CLI flag, config field, action input, and workflow input is documented with zero stale flags or broken links
