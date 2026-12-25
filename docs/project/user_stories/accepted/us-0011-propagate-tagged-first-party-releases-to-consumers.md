---
id: '0011'
title: "Propagate tagged first-party releases to consumers as gated pin-bump PRs"
status: Accepted
created: 2026-12-24
persona: "Dev"
target_bc: "release"
feature: "FEAT-REL-11"
governing_prd: "PRD-0008"
scenarios:
  - "First-party pin-only PRs pass the SpecOps gate without a trailer"
  - "Conventional commits since the last tag determine the next release"
  - "A provider release rewrites only that provider's pins in a consumer"
---

# US-0011 — Propagate tagged first-party releases to consumers as gated pin-bump PRs

## Governing PRD
- [`PRD-0008: Automated First-Party Release Propagation`](../../product/accepted/prd-0008-automated-first-party-release-propagation.md)

## User Story

**As** Dev,
**I want** provider merges to be tagged automatically and carried into every consumer as a CI-gated pin-bump PR,
**So that** fixes in `platform-ci`, `platform-cdk` and `identity-client` reach all services without hand-editing SHAs, while pins, lockfiles and the SpecOps gate stay enforced (ADR-0016).

## Acceptance Criteria

```gherkin
Scenario: First-party pin-only PRs pass the SpecOps gate without a trailer
  Given a consumer with first_party_owners = ["srmccray"] and a branch that only changes srmccray SHA pins, tag comments and lockfiles
  When Dev runs `uv run platform-ci specops-guard --verify-pr --base-ref main`
  Then the command exits 0, and exits 1 once the branch also changes any other line
```

```gherkin
Scenario: Conventional commits since the last tag determine the next release
  Given a provider repository tagged v0.2.0 followed by a feat commit and a docs commit
  When Dev runs `uv run platform-ci release next-version --json`
  Then the output reports current v0.2.0, next v0.3.0 and bump minor, and reports no release when only docs commits follow the tag
```

```gherkin
Scenario: A provider release rewrites only that provider's pins in a consumer
  Given a consumer pinning srmccray/platform-ci and srmccray/platform-cdk in workflows, package.json, pyproject.toml and a Dockerfile
  When Dev runs `uv run platform-ci bump-pins --repo srmccray/platform-cdk --sha <new-sha> --tag v0.3.0 --json`
  Then only the platform-cdk pins carry the new SHA, platform-ci pins are unchanged, and a second run reports no changes
```
