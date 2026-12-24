---
id: '0002'
title: "Enforce Action SHAs container digests npm pins and zero-CDN rules"
status: Accepted
created: 2026-12-23
persona: "Robin"
target_bc: "supply_chain"
feature: "FEAT-SUPP-02"
governing_prd: "PRD-0002"
scenarios:
  - "Fully pinned repository with Git-SHA npm dependency passes supply-chain gate"
  - "Unpinned Actions, floating containers, unhashed wheels, SHA drift, bare uvx, or CDN tags fail"
---

# US-0002 — Enforce Action SHAs container digests npm pins and zero-CDN rules

## Governing PRD
- [`PRD-0002: Supply-Chain Pinning and Cooldown Audit CLI`](../../product/accepted/prd-0002-supply-chain-pinning-and-cooldown-audit-cli.md)

## User Story

**As** Robin,
**I want** to run `uv run platform-ci supply-chain`,
**So that** 40-char Action SHAs (including top-level `actions/`), `@sha256:` container digests, `--require-hashes` wheels, exact or `git+https://...#<40-char-sha>` npm pins, cross-file Git-SHA sync, zero-`uvx`, and zero-CDN rules are enforced mechanically.

## Acceptance Criteria

```gherkin
Scenario: Fully pinned repository with Git-SHA npm dependency passes supply-chain gate
  Given a repository whose workflows and top-level actions use 40-char Action SHAs, containers use @sha256: digests, node_dirs use exact X.Y.Z or git+https://...#<40-char-sha> pins with .npmrc guards and package-lock.json, and HTML entrypoints load zero external CDNs
  When Robin runs `uv run platform-ci supply-chain`
  Then the command exits 0 with zero violations
```

```gherkin
Scenario: Unpinned Actions, floating containers, unhashed wheels, SHA drift, bare uvx, or CDN tags fail
  Given a repository containing a floating Action tag, version: latest, unpinned Docker image, --no-hashes wheel install, cross-file git_sha_packages drift, bare uvx call, or external CDN script tag
  When Robin runs `uv run platform-ci supply-chain`
  Then the command exits 1 listing every violating file and line number
```
