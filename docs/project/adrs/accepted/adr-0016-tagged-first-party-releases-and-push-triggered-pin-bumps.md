# ADR-0016: Tagged First-Party Releases and Push-Triggered Pin Bumps

## Status
Accepted

## Date
2026-12-24

## Context
Amends clause 5 of [ADR-0014](adr-0014-immutable-supply-chain-pinning-cooldown-and-git-sha-contracts.md) and clause 3 of [ADR-0015](adr-0015-decentralized-per-repo-specops-and-upstream-first-releases.md).

Every change to a provider repository (`platform-ci`, `platform-cdk`, `identity-service`'s `identity-client`) has to be carried into each consumer (`identity-service`, `movie-ranking-v2`, `local-weather`, `platform-cdk`) by hand. Each consumer needs a downstream `TASK-YYYY` and a PR that rewrites 40-char SHAs in workflows, `package.json`, `pyproject.toml` and `Dockerfile`, then regenerates `uv.lock` and `package-lock.json`. With four providers' worth of pins across four consumers, consumers drift (identity-service still pins `platform-cdk` at a pre-0.2.0 SHA) and every upstream fix costs several manual PRs.

ADR-0014's 7-day cooldown and human review protect against compromised **third-party** releases. First-party providers are already reviewed by their own PR gates before they merge, so a second review and a 7-day wait downstream add delay without adding scrutiny.

We considered Renovate (self-hosted and the hosted app). It updates SHA-pinned GitHub Actions natively, but npm `git+https://...#<sha>` and uv `rev = "<sha>"` pins need custom regex managers, npm needs a sidecar key to carry the tag, and lockfiles need either container-pinned tools or a separate re-lock workflow. A push-triggered bump, run with each consumer's own pinned toolchain, needs fewer moving parts.

## Decision
1. **Tagged releases from conventional commits.** On every green `main` CI run, a provider calls `reusable-release.yml`. `platform-ci release next-version` reads commits since the last `<tag-prefix>X.Y.Z` tag: a `!` or `BREAKING CHANGE:` footer bumps major, `feat` bumps minor, `fix`/`perf`/`revert` bump patch, and anything else releases nothing. Breaking changes bump major even below 1.0.0. The workflow pushes an annotated tag and a GitHub release. Version fields in `package.json`/`pyproject.toml` are not rewritten; the tag is the release identifier.
2. **Push-triggered pin bumps.** After tagging, the release workflow sends a `first-party-release` `repository_dispatch` (provider repo, tag, 40-char SHA, bump level) to each consumer listed in `[tool.platform_ci.release] consumers`. Each consumer's `bump-pins.yml` calls `reusable-bump-pins.yml`. That workflow runs `platform-ci bump-pins`, which rewrites only the SHAs on lines that reference the provider repo in workflows, actions, `package.json`, `pyproject.toml` and `Dockerfile*`, and sets `# <tag>` comments on `uses:` lines. It then regenerates the lockfiles with the consumer's pinned `uv` and `npm --ignore-scripts`, and force-pushes a single `platform-pins/<provider>` branch with one PR.
3. **Gated auto-merge.** Minor and patch bumps enable GitHub auto-merge, so they merge only after every required check passes, including `pr-aws-preflight --fail-on-replacement`. Major bumps open a PR for human review.
4. **First-party pin-bump exemption.** `specops-guard --verify-pr` accepts a PR without a `SpecOps-Task` trailer when every changed line outside `uv.lock`/`package-lock.json` differs from its counterpart only in 40-char SHAs or trailing `# vX.Y.Z` comments, on lines that reference a configured first-party owner (`[tool.platform_ci.specops_guard] first_party_owners`). Lockfile edits are allowed because `uv lock --check`, `npm ci` and `npm audit` still bind them to the manifests. The exemption is off unless owners are configured.
5. **Cross-repo credential.** One GitHub App (contents, pull requests and workflows write) installed on the polyrepo signs dispatches, branch pushes and PRs. Its client id and private key are repository secrets (`PLATFORM_BOT_CLIENT_ID`, `PLATFORM_BOT_PRIVATE_KEY`), passed to `actions/create-github-app-token`; `GITHUB_TOKEN` cannot push workflow files or trigger downstream CI.
6. **Third-party dependencies are unchanged.** `open-pull-requests-limit: 0`, the `>= 7 day` cooldown and human-reviewed updates still apply to everything outside the configured first-party owners.

## Consequences
- **Positive**: Provider fixes reach every consumer within minutes, as reviewed and CI-gated PRs. Downstream bump tasks disappear for non-breaking releases, and SHA pins, cross-file SHA parity and the supply-chain invariants stay in force.
- **Negative**: Each repository holds the GitHub App secrets. A provider regression ships to consumers as soon as their CI passes, so consumer gates (tests, `cdk diff` preflight) become the safety net. A pin bump that only touches workflows skips `pr-aws-preflight` until TASK-0026 lands.
