---
id: '0009'
title: "Migrate movie-ranking-v2 and then identity-service onto SHA-pinned platform-ci"
status: Accepted
created: 2026-12-23
persona: "Dev"
target_bc: "scaffold"
feature: "FEAT-SCAF-09"
governing_prd: "PRD-0006"
scenarios:
  - "Migrate movie-ranking-v2 first onto SHA-pinned platform-ci with full check and deploy parity"
  - "Migrate identity-service onto SHA-pinned platform-ci after movie-ranking-v2 cutover succeeds"
---

# US-0009 — Migrate movie-ranking-v2 and then identity-service onto SHA-pinned platform-ci

## Governing PRD
- [`PRD-0006: Polyrepo Service Bootstrap and Ecosystem Docs`](../../product/accepted/prd-0006-polyrepo-service-bootstrap-and-ecosystem-docs.md)

## User Story

**As** Dev,
**I want** to migrate `movie-ranking-v2` first and then `identity-service` onto 40-char SHA-pinned `platform-ci` workflows, composite actions, hooks, and CLI gates,
**So that** both production services eliminate ~1,600+ lines of duplicated CI boilerplate with zero `--no-dev` Lambda bloat and zero branch-protection or deploy regressions.

## Acceptance Criteria

```gherkin
Scenario: Migrate movie-ranking-v2 first onto SHA-pinned platform-ci with full check and deploy parity
  Given movie-ranking-v2 configured with [dependency-groups] dev platform-ci SHA pin, node_dirs=["infra", "web"], grandfathered=["web/src/api/schema.generated.ts"], 6-BC DAG, css_styles_dir="web/src/styles", git_sha_packages=["identity-client"], and MovieRankingV2Stack reusable callers
  When Dev runs `uv run platform-ci invariants --all`, `uv run platform-ci supply-chain`, `uv run platform-ci hooks install --check`, and `uv export --no-dev`
  Then all checks pass with zero runtime bloat, duplicated scripts are removed, and SpecOps Invariant & Health Check status names are preserved
```

```gherkin
Scenario: Migrate identity-service onto SHA-pinned platform-ci after movie-ranking-v2 cutover succeeds
  Given movie-ranking-v2 cutover has completed and identity-service is configured with [dependency-groups] dev platform-ci SHA pin, node_dirs=["infra"], cdn_html_globs=["portal/**/*.html"], IdentityServiceStack reusable callers with check-oidc enabled, and specops-guard
  When Dev runs `uv run platform-ci invariants --all`, `uv run platform-ci supply-chain`, `uv run platform-ci specops-guard --check-graph`, and `uv run platform-ci hooks install --check`
  Then all checks pass, OIDC/JWKS smoke and resource-scoped S3 IAM simulation succeed, and required branch-protection check names remain intact
```
