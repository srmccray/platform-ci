# Delivery Roadmap

## Milestone 1 (Complete): Core Invariants & Supply-Chain CLI (`PRD-0001`, `PRD-0002`)
- Implement `platform-ci invariants` (superset of `identity-service` + `movie-ranking-v2` file-limit, DDD AST purity, BC DAG, registry, link, and secret checks) driven by `[tool.platform_ci]`.
- Implement `platform-ci supply-chain` and `platform-ci dependency-audit --cooldown-days 7` with support for `node_dirs` and `git+https://...#<40-char-sha>` (`platform-cdk`) dependencies.

## Milestone 2 (Complete): SpecOps Lifecycle, Mutation, AWS Preflight & Shared Smoke/Docs (`PRD-0003`, `PRD-0004`, `PRD-0007`)
- Port `specops_guard` (bidirectional graph + `SpecOps-Task` PR/commit gate), `mutation-gate` (`>=80%` mutmut kill score), `branch-protection`, and parameterized `aws-preflight` (resource-scoped IAM simulation + `cdk diff` replacement detector).
- Extract zero-dependency `platform-ci smoke-check`, `platform-ci lambda-smoke`, and `platform-ci build-docs` (`PRD-0007`).

## Milestone 3 (Complete): Reusable GitHub Workflows & Composite Actions (`PRD-0005`)
- Author `actions/setup-toolchain`, `actions/verify-lambda-container`, `actions/verify-cdk`, and `reusable-{deploy-serverless,mutation,canary,deploy-pages,dependency-audit}.yml` with 100% SHA/digest pinning.

## Milestone 4 (In Progress): Service Bootstrap, Worktree Hooks & Polyrepo Migration (`PRD-0006`)
- Ship `platform-ci bootstrap` and worktree-safe `platform-ci hooks install [--repo] [--check]` and execute staged consumer cutovers onto `srmccray/platform-ci@<40-char-sha>`:
  1. **(Complete — `srmccray/movie-ranking-v2` PRs `#162`–`#165`, `@be25ed6e168eb668d8fd13c7ffd61c9ea1b5992d`)** Migrate `movie-ranking-v2` first as the canary consumer (retaining `web/`/`infra/` checks, `SpecOps Invariant & Health Check` status-check name, and zero `--no-dev` Lambda bloat).
  2. **(Proposed — `TASK-0018`)** Migrate `identity-service` second after `movie-ranking-v2` cutover succeeds (enabling `specops-guard`, OIDC/JWKS smoke checks, and resource-scoped S3 IAM simulation while preserving required branch-protection check names).
