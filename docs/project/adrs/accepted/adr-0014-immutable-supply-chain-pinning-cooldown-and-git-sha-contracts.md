# ADR-0014: Immutable Supply-Chain Pinning, Cooldown, and Git-SHA Contracts

## Status
Accepted

## Date
2026-12-21

## Context
Extends ADR-0011 and ports `identity-service` ADR-0020 across the `srmccray` polyrepo. Floating Action tags (`@v7`), `version: "latest"`, floating Docker tags, unhashed `--no-hashes` wheels, `npm install` without `--ignore-scripts`, bare `uvx` invocations, and unreviewed bot PRs expose CI and container builds to supply-chain compromise. Additionally, downstream repos will consume `srmccray/platform-cdk` via `git+https://github.com/srmccray/platform-cdk.git#<40-char-sha>` while keeping `npm ci --ignore-scripts`.

## Decision
Enforce the following across `platform-ci` and all consumer repositories:
1. **GitHub Actions**: Every `uses:` reference (including cross-repo reusable workflows and composite actions) must pin a 40-char hex commit SHA (or `./` local path). `version: "latest"` is forbidden.
2. **Containers & Wheels**: Every `Dockerfile` `FROM` / `COPY --from` (external), workflow `services.*.image`, `docker run ... image`, and `*compose*.y*ml` image must pin an `@sha256:` digest. `uv pip install` must pass `--require-hashes` (`--no-hashes` is forbidden).
3. **Node / CDK & `platform-cdk` Git SHA**: `package.json` files in configured `node_dirs` must use exact `X.Y.Z` versions **or** an immutable `git+https://github.com/...#<40-char-sha>` reference, paired with committed `package-lock.json` and `.npmrc` (`ignore-scripts=true`, `save-exact=true`, `package-lock=true`).
4. **Zero `uvx` & Zero External CDN**: Zero bare `uvx` calls in workflows, hooks, or `specops.toml`; zero external `http(s)://` `<script>`/`<link>` tags in static portal/web HTML entrypoints.
5. **Periodic Human-Reviewed Updates**: `open-pull-requests-limit: 0` in `.github/dependabot.yml` plus monthly read-only `dependency-audit` enforcing a `>= 7 day` release-age cooldown.

## Consequences
- **Positive**: Centralizes SHA/digest refreshes in `platform-ci` and closes floating-tag, postinstall, and fresh-release attack vectors across all services.
- **Negative**: Requires human lockfile review when bumping `platform-ci` or `platform-cdk` commit SHAs downstream.
