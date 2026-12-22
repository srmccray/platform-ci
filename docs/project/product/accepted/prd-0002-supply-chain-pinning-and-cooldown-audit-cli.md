---
id: '0002'
title: Supply-Chain Pinning and Cooldown Audit CLI
status: Accepted
created: 2026-12-21
target_persona: Robin
component: supply_chain
---

# PRD-0002 — Supply-Chain Pinning and Cooldown Audit CLI

## Who this is for

- **Robin**: Enforces ADR-0014 immutable pinning, zero-CDN asset rules, and `>= 7 day` release-age cooldown across Python, Node/CDK, GitHub Actions, and Docker images.

## What the person cannot do today

- `movie-ranking-v2/scripts/supply_chain_invariants.py` checks `infra/` and `web/`, whereas `identity-service/scripts/supply_chain_invariants.py` only checks `infra/`, and neither yet permits `git+https://github.com/...#<40-char-sha>` pins for consuming `platform-cdk` under `npm ci --ignore-scripts`.

## What good looks like

1. `uv run platform-ci supply-chain` validates 40-char hex SHA pins on all GitHub Actions `uses:` lines (including `org/repo/.github/workflows/*@<sha>` and `org/repo/actions/*@<sha>`), forbids `version: "latest"`, and requires `@sha256:` digests in `Dockerfile`, `.github/workflows/*.yml`, and `*compose*.y*ml`.
2. Container wheel checks forbid `--no-hashes` and require `--require-hashes` on `uv pip install`.
3. Node checks iterate over configured `node_dirs` (e.g., `["infra"]`, `["infra", "web"]`), verifying exact `X.Y.Z` pins **or** `git+https://...#<40-char-sha>` dependencies, committed `package-lock.json`, and `.npmrc` containing `ignore-scripts=true`, `save-exact=true`, and `package-lock=true`.
4. Zero bare `uvx` calls in workflows, hooks, or `specops.toml`, and zero external `http(s)://` `<script>`/`<link>` tags in configured static HTML globs (`portal/**/*.html`, `web/index.html`).
5. `uv run platform-ci dependency-audit --cooldown-days 7` prints the exact ISO-8601 UTC cutoff timestamp and `uv lock --exclude-newer` / `npm` review commands.

## What this does not do

- Modify lockfiles (`uv.lock`, `package-lock.json`) or bypass `>= 7 day` release-age cooldowns.

## Checkable Outcomes

1. `uv run platform-ci supply-chain` exits `0` when all Actions, containers, `node_dirs`, `uvx` rules, and HTML CDN rules pass, and exits `1` listing every file and line number in violation.
2. `is_exact_npm_version()` (or equivalent validator) accepts both exact `X.Y.Z` semver strings and `git+https://github.com/...#<40-char-hex>` pins while rejecting `^`, `~`, `>=`, `*`, `latest`, and unpinned git branch/tag refs.
3. `uv run platform-ci dependency-audit --cooldown-days 7 --json` outputs valid JSON with `cutoff_iso` set to `now - 7 days` in UTC.

## Linked User Stories

<!-- Added when decomposed into vertical slices -->

## Implementing Backlog Tasks

<!-- Added when decomposed into vertical slices -->
