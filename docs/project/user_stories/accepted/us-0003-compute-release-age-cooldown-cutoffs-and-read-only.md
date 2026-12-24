---
id: '0003'
title: "Compute release-age cooldown cutoffs and read-only audit commands"
status: Accepted
created: 2026-12-23
persona: "Robin"
target_bc: "supply_chain"
feature: "FEAT-SUPP-03"
governing_prd: "PRD-0002"
scenarios:
  - "Cooldown audit outputs UTC cutoff_iso and refresh commands"
  - "Cooldown shorter than 7 days is rejected without emergency CVE override"
---

# US-0003 — Compute release-age cooldown cutoffs and read-only audit commands

## Governing PRD
- [`PRD-0002: Supply-Chain Pinning and Cooldown Audit CLI`](../../product/accepted/prd-0002-supply-chain-pinning-and-cooldown-audit-cli.md)

## User Story

**As** Robin,
**I want** to run `uv run platform-ci dependency-audit --cooldown-days 7`,
**So that** periodic human-reviewed dependency refreshes enforce a `>= 7 day` release-age cooldown without mutating lockfiles.

## Acceptance Criteria

```gherkin
Scenario: Cooldown audit outputs UTC cutoff_iso and refresh commands
  Given a repository with uv.lock and configured node_dirs
  When Robin runs `uv run platform-ci dependency-audit --cooldown-days 7 --json`
  Then the command exits 0 and emits JSON containing cutoff_iso equal to UTC now minus 7 days and manual refresh commands
```

```gherkin
Scenario: Cooldown shorter than 7 days is rejected without emergency CVE override
  Given a periodic dependency audit invocation
  When Robin runs `uv run platform-ci dependency-audit --cooldown-days 3` without --allow-emergency-cve
  Then the command exits 1 enforcing the minimum 7-day cooldown policy
```
