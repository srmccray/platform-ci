---
id: '0010'
title: "Onboard autonomous agents and new polyrepo projects with drift-checked documentation"
status: Accepted
created: 2026-12-23
persona: "Dev"
target_bc: "scaffold"
feature: "FEAT-SCAF-10"
governing_prd: "PRD-0006"
scenarios:
  - "Polyrepo agent onboarding docs and technical references stay 100% synchronized with CLI, config, actions, and workflows"
---

# US-0010 — Onboard autonomous agents and new polyrepo projects with drift-checked documentation

## Governing PRD
- [`PRD-0006: Polyrepo Service Bootstrap and Ecosystem Docs`](../../product/accepted/prd-0006-polyrepo-service-bootstrap-and-ecosystem-docs.md)

## User Story

**As** Dev,
**I want** a clear root `README.md`, a copy-pasteable AI agent new-project onboarding playbook, and drift-checked Diataxis reference docs,
**So that** autonomous agents and engineers spinning up Project #3+ integrate `srmccray/platform-ci` accurately without stale flags, broken links, or runtime bloat.

## Acceptance Criteria

```gherkin
Scenario: Polyrepo agent onboarding docs and technical references stay 100% synchronized with CLI, config, actions, and workflows
  Given root README.md, agent onboarding playbook, CLI reference, and workflows-and-config reference
  When Robin verifies CLI help flags, PlatformCiConfig dataclass fields, composite action inputs, reusable workflow inputs, and Markdown links
  Then every CLI flag, config field, action input, and workflow input is documented with zero stale flags or broken links
```
