# platform-ci

**Shared GitHub Actions workflows, SHA-pinned composite actions, worktree-safe SpecOps git hooks, and pure-stdlib Python 3.13 CLI for the `srmccray` polyrepo ecosystem.**

Live Diataxis documentation & 2D SpecOps dependency graph: **[https://srmccray.github.io/platform-ci/](https://srmccray.github.io/platform-ci/)**

---

## Polyrepo Ecosystem Topology

```mermaid
flowchart TD
    CI["srmccray/platform-ci (@40-char-sha)"]
    CDK["srmccray/platform-cdk (#40-char-sha)"]
    ID["srmccray/identity-service (auth.stephenmccray.com)"]
    MR["srmccray/movie-ranking-v2 (movies.stephenmccray.com)"]
    P3["Project #3+ (New Serverless Services)"]

    CI -->|dev-only CLI & reusable workflows| ID
    CI -->|dev-only CLI & reusable workflows| MR
    CI -->|bootstrap + reusable workflows| P3
    CDK -->|shared AWS CDK constructs| ID
    CDK -->|shared AWS CDK constructs| MR
    CDK -->|shared AWS CDK constructs| P3
    ID -->|identity-client OIDC & JWKS| MR
    ID -->|identity-client OIDC & JWKS| P3
```

| Repository | Role | Consumes `platform-ci` Via |
|---|---|---|
| `srmccray/platform-ci` | Upstream CLI, hooks, actions, reusable workflows | Self-gated (`CI Quality Gate (platform-ci)`) |
| `srmccray/identity-service` | Hosted OIDC/JWKS/AuthN/AuthZ + `identity-client` | `[dependency-groups] dev` + 5 reusable callers (`M6`) |
| `srmccray/movie-ranking-v2` | FastAPI + React SPA serverless app | `[dependency-groups] dev` + 5 reusable callers (`M17`) |
| `srmccray/platform-cdk` | Shared AWS CDK L3 serverless constructs | `node_dirs = ["."]` invariants & supply-chain checks |
| `Project #3+` | New downstream services | [`srmccray/project-template`](https://github.com/srmccray/project-template) (`init_project.py`) + `platform-ci` |

---

## Quick-Start for AI Agents Spinning Up a New Project

Autonomous coding agents spinning up a new repository in this polyrepo should follow this **5-Step Agent Fast-Path** (see [AI Agent Playbook: Spin Up a New Polyrepo Project](docs/how-to/agent-new-project-onboarding.md) for copy-pasteable templates):

1. **Resolve the latest 40-char commit SHA** on `srmccray/platform-ci` `main`:
   ```bash
   PLATFORM_CI_SHA=$(gh api repos/srmccray/platform-ci/commits/main --jq .sha)
   ```
2. **Add `platform-ci` strictly to `[dependency-groups] dev`** in `pyproject.toml` (never in `[project].dependencies` — `ADR-0013`), lock, and verify zero runtime bloat:
   ```bash
   uv lock && uv sync --locked
   ! uv export --frozen --no-dev --no-editable --no-emit-workspace | grep -i platform-ci
   ```
3. **Configure `[tool.platform_ci.*]` and scaffold workflows, hooks, Dependabot & `Dockerfile`**:
   ```bash
   uv run platform-ci bootstrap --dir . --ci-sha "$PLATFORM_CI_SHA" --service-name my-service --stack-name MyServiceStack
   uv run platform-ci hooks install --repo .
   ```
4. **Configure GitHub repo secrets/variables, Pages, and branch protection**:
   - Set secret `AWS_DEPLOY_ROLE_ARN` (and optional `AWS_PREFLIGHT_ROLE_ARN`), repo vars `ENABLE_CDK_DEPLOY` / `ENABLE_SMOKE_CHECK`, enable GitHub Pages (`build_type: workflow`), and run:
     ```bash
     uv run platform-ci branch-protection --apply
     ```
5. **Run full local preflight before opening PR #1**:
   ```bash
   uv run platform-ci invariants --all
   uv run platform-ci supply-chain
   uv run platform-ci specops-guard --check-graph
   uv run spec-ops health
   uv run pytest
   ```

---

## Hard Polyrepo Invariants

1. **Zero-Runtime-Bloat Stdlib Core (`ADR-0013`)**: `[project].dependencies = []` is pure Python 3.13 stdlib (with `boto3` isolated under `[project.optional-dependencies] aws`). Downstream services install `platform-ci` solely in `[dependency-groups] dev` so `uv export --no-dev` Lambda container images stay minimal.
2. **Immutable Supply-Chain Pinning & Cooldown (`ADR-0014`)**: Every GitHub Action `uses:` is pinned to a 40-char commit SHA, every Docker image to an `@sha256:` digest, every Python wheel to `--require-hashes` (or `--no-deps` for SHA-pinned git/workspace packages), Dependabot auto-PRs are disabled (`open-pull-requests-limit: 0`), and periodic human-reviewed updates enforce a `>= 7 day` release-age cooldown.
3. **Decentralized SpecOps & Upstream-First Releases (`ADR-0015`)**: Each repo owns its own `docs/project/` PMaC graph and `docs/project/backlog/`. Workflow/CLI updates land in `srmccray/platform-ci` `main` first, then downstream repos bump their pinned 40-char SHA.

---

## Documentation Map (Diataxis)

- **Start Here**: [Documentation Home](docs/index.md) | [Getting Started Tutorial](docs/tutorials/01-getting-started.md)
- **How-To Guides**:
  - [AI Agent Playbook: Spin Up a New Polyrepo Project](docs/how-to/agent-new-project-onboarding.md)
  - [Bootstrap a New Polyrepo Service](docs/how-to/bootstrap-project.md)
  - [Migrate an Existing Polyrepo Service](docs/how-to/migrate-existing-polyrepo-service.md)
- **Technical Reference**:
  - [CLI Reference](docs/reference/cli.md)
  - [Workflows, Composite Actions & Configuration Reference](docs/reference/workflows-and-config.md)
- **Explanation & Governance**:
  - [Polyrepo Audit & Extraction Blueprint](docs/explanation/polyrepo-audit-and-extraction-blueprint.md)
  - [Project Management as Code (PMaC)](docs/explanation/project-management-as-code.md)
  - [Operating Manual (`AGENTS.md` mirror)](docs/operating-manual.md) | [Contributing to Docs](docs/contributing.md)

---

## Developing `platform-ci`

```bash
uv lock --check
uv run ruff check src tests
uv run mypy src
uv run pytest
uv run mutmut run
uv run spec-ops health --architecture --security
uv run spec-ops schema check
uv run spec-ops trace --verify
uv run spec-ops docs build
```
