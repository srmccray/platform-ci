# User Personas

Archetypes representing the engineers and operators consuming `platform-ci` across the `srmccray` polyrepo.

---

## 1. Dev — The Polyrepo Application Developer
- **Role**: Builds and maintains serverless Python + TypeScript/SPA services (`identity-service`, `movie-ranking-v2`, and Project #3).
- **Context**: Works inside isolated git worktrees (`feat/<task-id>`) using `uv` and `npm ci --ignore-scripts`.
- **Pain Points**:
  - Copying 1,000+ lines of `scripts/` and `.github/workflows/` boilerplate when starting each new repo.
  - Discovering drift between local preflight checks and GitHub Actions CI only after opening a PR.
- **Goals**:
  - Bootstrap a new SpecOps + ADR-0020 compliant service repo via `uv run platform-ci bootstrap`.
  - Run the exact same invariant, supply-chain, and mutation checks locally and in CI via `uv run platform-ci ...`.
- **Success signals**: `platform-ci bootstrap` generates valid, lint-passing caller workflows and hooks; local preflight matches CI exit codes 1:1.

---

## 2. Robin — The AI Guardrails & Supply-Chain Reviewer
- **Role**: Audits agent-authored pull requests, SpecOps traceability graphs, and ADR-0020 dependency pinning compliance.
- **Pain Points**:
  - Unpinned GitHub Actions tags, floating npm/Python ranges, or unhashed Docker wheels sneaking into repos.
  - Domain modules importing infrastructure (`fastapi`, `sqlalchemy`, `boto3`) or violating bounded-context DAG boundaries.
  - Non-docs PRs landing without an active `status: Refined` `SpecOps-Task: TASK-XXXX` trailer.
- **Goals**:
  - Enforce all SpecOps, DDD AST, supply-chain, and mutation gates mechanically via one versioned `platform-ci` CLI.
  - Review periodic human-approved dependency updates using a `>= 7 day` release-age cooldown.
- **Success signals**: Zero unpinned Action SHAs, zero unhashed wheels, 100% SpecOps graph integrity, and `>= 80%` mutation kill scores.

---

## 3. Ops — The Serverless Release & Security Operator
- **Role**: Owns AWS OIDC deployments, CloudFormation safety checks, container CVE scanning, and live production canaries.
- **Pain Points**:
  - Maintaining 300+ line `deploy.yml` pipelines across multiple repos where improvements (like Trivy scans or S3 empty-bucket bootstrap) drift.
  - Accidental CloudFormation resource replacements or missing IAM permissions discovered mid-deploy instead of on the PR.
- **Goals**:
  - Centralize AWS preflight (`cdk diff` replacement detection + resource-scoped IAM simulation) and serverless rollout (`reusable-deploy-serverless.yml`) with automatic Lambda `live` alias rollback.
  - Run scheduled synthetic canaries and monthly read-only dependency audits across all services from one pinned workflow version.
- **Success signals**: Every service consumes `reusable-deploy-serverless.yml` at a 40-char SHA; smoke failures roll back `live` aliases automatically.
