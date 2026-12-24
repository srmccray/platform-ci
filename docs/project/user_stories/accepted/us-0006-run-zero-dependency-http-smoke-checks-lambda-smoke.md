---
id: '0006'
title: "Run zero-dependency HTTP smoke checks Lambda smoke checks and static docs builds"
status: Accepted
created: 2026-12-23
persona: "Ops"
target_bc: "scaffold"
feature: "FEAT-SCAF-06"
governing_prd: "PRD-0007"
scenarios:
  - "Zero-dependency HTTP smoke checker validates healthz, SPA HTML, and optional OIDC endpoints"
  - "Lambda smoke verifier checks zip size budget and offline API Gateway v2 handler responses"
  - "Static Diataxis docs builder compiles Markdown into HTML with rewritten links"
---

# US-0006 — Run zero-dependency HTTP smoke checks Lambda smoke checks and static docs builds

## Governing PRD
- [`PRD-0007: Shared Smoke Verification and Static Docs Builder CLI`](../../product/accepted/prd-0007-shared-smoke-verification-and-static-docs-builder-cli.md)

## User Story

**As** Ops,
**I want** `uv run platform-ci smoke-check`, `uv run platform-ci lambda-smoke`, and `uv run platform-ci build-docs`,
**So that** post-deploy synthetic probes, offline Lambda container/archive smoke checks, and GitHub Pages Diataxis site builds use one tested stdlib implementation across all repos.

## Acceptance Criteria

```gherkin
Scenario: Zero-dependency HTTP smoke checker validates healthz, SPA HTML, and optional OIDC endpoints
  Given a live HTTP server serving /healthz?check_db=true, root HTML, and optional OIDC discovery/JWKS endpoints
  When Ops runs `uv run platform-ci smoke-check --base-url <url> --json`
  Then the command exits 0 with structured JSON results using stdlib urllib.request and retries transient errors
```

```gherkin
Scenario: Lambda smoke verifier checks zip size budget and offline API Gateway v2 handler responses
  Given an API Gateway v2 Lambda handler module and optional zip archive
  When Ops runs `uv run platform-ci lambda-smoke --handler-module <mod> --max-zip-mb 35`
  Then the command exits 0 when /healthz returns HTTP 200 and the archive is within budget, and exits 1 otherwise
```

```gherkin
Scenario: Static Diataxis docs builder compiles Markdown into HTML with rewritten links
  Given a docs/ directory containing Diataxis Markdown, GFM tables, fenced code, and relative .md links
  When Ops runs `uv run platform-ci build-docs --docs-dir docs --out site --base-url /platform-ci/`
  Then the command exits 0 and writes static HTML pages with .md links rewritten to .html
```
