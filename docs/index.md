# platform-ci Documentation

Welcome to **platform-ci** — the shared GitHub Actions workflows, SHA-pinned composite actions, and pure-stdlib CLI for the `srmccray` polyrepo (`identity-service`, `movie-ranking-v2`, `platform-cdk`, and new services).

This documentation follows the four-quadrant **Diataxis framework**:

- **Tutorials**: [Getting Started with platform-ci](tutorials/01-getting-started.md) — install the toolchain and run your first local preflight gates.
- **How-To Guides**:
  - [Bootstrap a New Polyrepo Service](how-to/bootstrap-project.md) — scaffold Project #3 with `platform-ci bootstrap` and worktree-safe hooks.
  - [Migrate an Existing Polyrepo Service](how-to/migrate-existing-polyrepo-service.md) — cut over `movie-ranking-v2`, `identity-service`, and `platform-cdk` onto SHA-pinned `platform-ci`.
- **Technical Reference**:
  - [CLI Reference](reference/cli.md) — all 12 `platform-ci` subcommands and `spec-ops` lifecycle commands.
  - [Workflows, Actions & Config Reference](reference/workflows-and-config.md) — `[tool.platform_ci.*]` tables, composite actions, and `reusable-*.yml` contracts.
- **Explanation**:
  - [Polyrepo Audit & Extraction Blueprint](explanation/polyrepo-audit-and-extraction-blueprint.md) — cross-repo inventory, pinned SHAs, and service-specific boundaries.
  - [Project Management as Code](explanation/project-management-as-code.md) — SpecOps PMaC design philosophy and hard invariants.

---

## Interactive 2D Graph Visualizer

Explore our living project dependency graph in real time:

**[Launch Interactive 2D Graph Visualizer](visualizer/)**
