# Project Management as Code (PMaC)

`platform-ci` and every service in the `srmccray` polyrepo use **SpecOps** to version-lock specifications, architecture decisions, and verification criteria directly in git alongside implementation code (`ADR-0001`).

---

## Core Principles

1. **Decentralized Per-Repo SpecOps (`ADR-0015`)**: Each repository (`platform-ci`, `identity-service`, `movie-ranking-v2`, `platform-cdk`, Project #3+) owns its own `docs/project/` directory, `PRIORITY.md`, and `ROADMAP.md`. Cross-repo dependencies are coordinated through immutable 40-char Git SHAs rather than coupled backlog files.
2. **Bidirectional Relational Traceability**: Every task traces cleanly across `Personas -> PRDs -> User Stories -> Tasks -> ADRs -> Commits`, verified mechanically by `uv run platform-ci specops-guard --check-graph` and `uv run spec-ops trace --verify`.
3. **Worktree Concurrency & Backlog Isolation (`ADR-0005`)**: Feature branches (`feat/*`, `task/*`) and `.worktrees/<task-id>` sandboxes never edit `docs/project/backlog/`. Backlog transitions happen atomically upon integration onto `main` (or dedicated `chore/*` / `sync/*` closure PRs).
4. **Hard Anti-Rot & Quality Invariants**:
   - Source and test files remain strictly under `500` lines (`warn_lines = 400`, `ADR-0002`).
   - Tests exercise public frontdoors with zero private mock backdoors (`ADR-0003`).
   - Domain layers remain isolated from infrastructure packages and cyclic bounded-context imports (`ADR-0007`).
   - Supply-chain pins enforce 40-char Action SHAs, `@sha256:` container digests, `--require-hashes` wheels, and `>= 7 day` cooldown audits (`ADR-0014`).
