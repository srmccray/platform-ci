# platform-ci Documentation

Welcome to **platform-ci** — the shared GitHub Actions workflows, SHA-pinned composite actions, worktree-safe SpecOps git hooks, and pure-stdlib CLI for the `srmccray` polyrepo (`identity-service`, `movie-ranking-v2`, `platform-cdk`, and new services).

> **For AI Coding Agents**: If you are spinning up a new repository or integrating `platform-ci` into a service, start with the [AI Agent Playbook: Spin Up a New Polyrepo Project](how-to/agent-new-project-onboarding.md) and the [Workflows, Actions & Config Reference](reference/workflows-and-config.md).

---

## Polyrepo Architecture

```mermaid
flowchart LR
    PCI["platform-ci (@40-char-sha)"] --> ID["identity-service"]
    PCI --> MR["movie-ranking-v2"]
    PCI --> NEW["Project #3+"]
    CDK["platform-cdk (#40-char-sha)"] --> ID
    CDK --> MR
    CDK --> NEW
```

---

## Diataxis Quadrants

- **Tutorials**: [Getting Started with platform-ci](tutorials/01-getting-started.md) — install the toolchain and run your first local preflight gates.
- **How-To Guides**:
  - [AI Agent Playbook: Spin Up a New Polyrepo Project](how-to/agent-new-project-onboarding.md) — end-to-end checklist, archetypes, `Dockerfile` patterns, and pitfalls for autonomous agents.
  - [Bootstrap a New Polyrepo Service](how-to/bootstrap-project.md) — scaffold Project #3 with `platform-ci bootstrap` and worktree-safe hooks.
  - [Migrate an Existing Polyrepo Service](how-to/migrate-existing-polyrepo-service.md) — cut over `movie-ranking-v2`, `identity-service`, and `platform-cdk` onto SHA-pinned `platform-ci`.
  - [Automate First-Party Releases and Pin Bumps](how-to/automate-first-party-releases.md) — tag providers from conventional commits and notify consumers (ADR-0016).
- **Technical Reference**:
  - [CLI Reference](reference/cli.md) — all 14 `platform-ci` subcommands, exact flags, exit codes, and `spec-ops` lifecycle commands.
  - [Workflows, Actions & Config Reference](reference/workflows-and-config.md) — all `[tool.platform_ci.*]` tables, composite actions, and `reusable-*.yml` contracts.
- **Explanation**:
  - [Polyrepo Audit & Extraction Blueprint](explanation/polyrepo-audit-and-extraction-blueprint.md) — cross-repo inventory, pinned SHAs, and service-specific boundaries.
  - [Project Management as Code (PMaC)](explanation/project-management-as-code.md) — decentralized per-repo SpecOps, worktree isolation, and hard invariants.

---

## Interactive 2D Graph Visualizer

Explore our living project dependency graph in real time:

**[Launch Interactive 2D Graph Visualizer](visualizer/)**
