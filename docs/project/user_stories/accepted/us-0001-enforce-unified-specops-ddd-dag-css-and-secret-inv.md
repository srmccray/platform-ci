---
id: '0001'
title: "Enforce unified SpecOps DDD DAG CSS and secret invariants"
status: Accepted
created: 2026-12-23
persona: "Robin"
target_bc: "invariants"
feature: "FEAT-INVA-01"
governing_prd: "PRD-0001"
scenarios:
  - "Compliant repository passes all invariant checks"
  - "Violations report file-path and line-level diagnostics and exit 1"
  - "Project-specific invariant configuration overrides defaults"
---

# US-0001 — Enforce unified SpecOps DDD DAG CSS and secret invariants

## Governing PRD
- [`PRD-0001: Unified SpecOps, DDD, and Architecture Invariants CLI`](../../product/accepted/prd-0001-unified-specops-ddd-and-architecture-invariants-cli.md)

## User Story

**As** Robin,
**I want** to run `uv run platform-ci invariants --all` across any polyrepo service,
**So that** file length limits, DDD domain purity, `[tool.mutmut] only_mutate` sync, bounded-context DAGs, registries, links, CSS tokens, and secret scans are enforced identically locally and in CI.

## Acceptance Criteria

```gherkin
Scenario: Compliant repository passes all invariant checks
  Given a repository with compliant source files, pure domain modules synced with mutmut only_mutate, acyclic bounded contexts, synced REGISTRY.md and PRIORITY.md, valid relative Markdown links, defined CSS tokens, and zero secrets
  When Robin runs `uv run platform-ci invariants --all`
  Then the command exits 0 with a summary report
```

```gherkin
Scenario: Violations report file-path and line-level diagnostics and exit 1
  Given a repository containing a file over 499 lines, a forbidden infrastructure import in a domain module, a bounded-context DAG cycle, an undefined CSS var(--token), or a matching secret pattern
  When Robin runs `uv run platform-ci invariants --all`
  Then the command exits 1 and outputs file-path diagnostics for every violation
```

```gherkin
Scenario: Project-specific invariant configuration overrides defaults
  Given a repository pyproject.toml defining [tool.platform_ci.invariants] with custom source_roots, grandfathered, bc_names, allowed_bc_deps, css_styles_dir, and extra_domain_modules
  When Robin runs `uv run platform-ci invariants --all`
  Then the CLI applies the configured overrides without modifying platform-ci source code
```
