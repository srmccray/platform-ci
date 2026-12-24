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

1. `uv run platform-ci supply-chain` validates 40-char hex SHA pins on all GitHub Actions `uses:` lines (across `.github/workflows/*.y*ml`, `.github/actions/**/*.y*ml`, and top-level `actions/**/*.y*ml`), forbids `version: "latest"`, and requires `@sha256:` digests in `Dockerfile`, `.github/workflows/*.yml`, and `*compose*.y*ml`.
2. Container wheel checks forbid `--no-hashes` and require `--require-hashes` on `uv pip install`, while configurable `git_sha_packages` verify cross-file 40-char Git SHA parity across `pyproject.toml`, `uv.lock`, and `Dockerfile`.
3. Node checks iterate over configured `node_dirs` (including `"."` for pure CDK packages like `platform-cdk`, `["infra"]`, or `["infra", "web"]`), verifying exact `X.Y.Z` pins **or** `git+https://...#<40-char-sha>` dependencies, committed `package-lock.json`, and `.npmrc` containing `ignore-scripts=true`, `save-exact=true`, and `package-lock=true`.
4. Zero bare `uvx` calls in workflows, hooks, or `specops.toml`, and zero external `http(s)://` `<script>`/`<link>` tags in configured static HTML globs (`portal/**/*.html`, `web/index.html`).
5. `uv run platform-ci dependency-audit --cooldown-days 7` prints the exact ISO-8601 UTC cutoff timestamp and `uv lock --exclude-newer` / `npm` review commands.

## What this does not do

- Modify lockfiles (`uv.lock`, `package-lock.json`) or bypass `>= 7 day` release-age cooldowns.

## Checkable Outcomes

1. `uv run platform-ci supply-chain` exits `0` when all Actions, containers, `node_dirs`, `uvx` rules, and HTML CDN rules pass, and exits `1` listing every file and line number in violation.
2. `is_exact_npm_version()` (or equivalent validator) accepts both exact `X.Y.Z` semver strings and `git+https://github.com/...#<40-char-hex>` pins while rejecting `^`, `~`, `>=`, `*`, `latest`, and unpinned git branch/tag refs.
3. `uv run platform-ci dependency-audit --cooldown-days 7 --json` outputs valid JSON with `cutoff_iso` set to `now - 7 days` in UTC.

## Linked User Stories

- [`US-0002`: Enforce Action SHAs container digests npm pins and zero-CDN rules](../../user_stories/accepted/us-0002-enforce-action-shas-container-digests-npm-pins-and.md)
- [`US-0003`: Compute release-age cooldown cutoffs and read-only audit commands](../../user_stories/accepted/us-0003-compute-release-age-cooldown-cutoffs-and-read-only.md)

## Implementing Backlog Tasks

- [`TASK-0004`: GitHub Actions SHA container digest and Dockerfile wheel-hash verifier](../../backlog/complete/0004-github-actions-sha-container-digest-and-dockerfile.md)
- [`TASK-0005`: Node exact and Git-SHA pinning cross-file SHA sync zero-uvx zero-CDN and CLI](../../backlog/complete/0005-node-exact-and-git-sha-pinning-cross-file-sha-sync.md)
- [`TASK-0006`: Release-age cooldown cutoff calculator and read-only dependency-audit CLI](../../backlog/complete/0006-release-age-cooldown-cutoff-calculator-and-read-on.md)
- [`TASK-0015`: Harden CLI AWS IAM ARNs specops-guard commit gate hooks and supply-chain sync for consumer cutover](../../backlog/complete/0015-harden-cli-aws-iam-arns-specops-commit-gate-hooks-.md)
- [`TASK-0018`: Harden CLI, hooks, and workflows for UV workspace, portal, and OIDC parity](../../backlog/complete/0018-harden-cli-hooks-and-workflows-for-uv-workspace-po.md)
