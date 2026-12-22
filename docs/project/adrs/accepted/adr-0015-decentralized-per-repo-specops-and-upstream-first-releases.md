# ADR-0015: Decentralized Per-Repo SpecOps and Upstream-First Releases

## Status
Accepted

## Date
2026-12-21

## Context
With `platform-ci`, `platform-cdk`, `identity-service`, `movie-ranking-v2`, and Project #3 forming a polyrepo, we evaluated whether to centralize PRDs, user stories, and backlogs into a single meta-repo. Centralizing specs into a separate repo breaks `pytest-bdd` story discovery, `specops_guard --verify-pr` task-trailer validation, and `spec-ops worktree create` branch isolation.

## Decision
1. Every repository in the polyrepo maintains its own sovereign `docs/project/` SpecOps graph (`PERSONAS.md`, PRDs, BDD stories, ADRs, `backlog/`).
2. Cross-repo ecosystem architecture docs (`docs/explanation/`) and service bootstrap templates (`platform-ci bootstrap`) live inside `platform-ci` so written polyrepo standards and the automated code enforcing them stay version-locked in the same commit.
3. Cross-repo changes follow an **Upstream-First, SHA-Pinned** protocol: complete and merge `TASK-XXXX` in the provider repo (`platform-ci`, `platform-cdk`, `identity-service`), then open a downstream `TASK-YYYY` bumping the 40-char SHA pin.

## Consequences
- **Positive**: Zero spec-to-code drift; every repo remains self-contained for autonomous SpecOps workers.
- **Negative**: Cross-repo features require two sequential tasks (provider merge -> consumer SHA bump).
