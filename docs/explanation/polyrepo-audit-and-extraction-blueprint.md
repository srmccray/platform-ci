# Polyrepo Audit & Extraction Blueprint (`platform-ci` + `platform-cdk`)

This reference captures the cross-repository audit conducted across `identity-service` and `movie-ranking-v2` on 2026-12-21 so implementation work in `platform-ci` and `platform-cdk` preserves every guardrail, SHA, and subtle difference.

---

## 1. Workflow Duplication & Drift Matrix

| Workflow | `identity-service` | `movie-ranking-v2` | Target in `platform-ci` |
|---|---|---|---|
| `mutation.yml` | 31 lines (`mutmut run`, `>=80%`, `--require-mutants`) | Byte-for-byte identical | `reusable-mutation.yml` |
| `canary.yml` | Cron `0 */6 * * *`, hardcoded `auth.stephenmccray.com` | Cron `17 * * * *`, `vars.DOMAIN_NAME`, `ENABLE_SMOKE_CHECK` gate | `reusable-canary.yml` |
| `deploy-pages.yml` | Auto-push on `docs/**`, `src/**`, `build_docs.py` | `workflow_dispatch` only | `reusable-deploy-pages.yml` |
| `dependency-audit.yml` | Monthly `0 8 1 * *` (`pip-audit`, `npm audit`, 7-day cooldown) | **Missing** (drifted) | `reusable-dependency-audit.yml` |
| `ci.yml` | Path-filtered (`dorny/paths-filter`), unit tests, Playwright, portal/infra | Always-on Postgres 16 + Alembic, `specops_guard.py --verify-pr`, `web/`, QEMU+Trivy | Composite actions (`setup-toolchain`, `verify-lambda-container`, `verify-cdk`) |
| `deploy.yml` | 360 lines (includes Trivy in `test-and-verify`, `PortalBucketName`, `portal/`) | 304 lines (no Trivy in `deploy.yml`, `SiteBucketName`, `web/` build + empty-bucket bootstrap) | `reusable-deploy-serverless.yml` |

---

## 2. Python `scripts/*.py` Consolidation Map

| Capability | `identity-service` | `movie-ranking-v2` | Target Module in `platform-ci` |
|---|---|---|---|
| File limits, IDs, registries, links | `scripts/ci_invariants.py` (`src`, `packages`, `portal`, `infra`) | `scripts/ci_invariants.py` (+ `warn_lines=400`, `grandfathered`, `[tool.mutmut] only_mutate` sync, AST DDD purity, BC DAG, CSS `var(--token)`, `PRIORITY.md` sync, secret regexes) | `platform_ci.invariants` (`PRD-0001`) |
| Supply-chain pinning | `scripts/supply_chain_invariants.py` (`infra/` only, `portal/**/*.html`) | `scripts/supply_chain_invariants.py` (`infra/` + `web/`, `web/index.html`, `identity-client` Git-SHA drift) | `platform_ci.supply_chain` (`PRD-0002`, + top-level `actions/`, root `"."` `node_dirs` for `platform-cdk`, `git+#<40-sha>` npm, configurable `git_sha_packages`) |
| Cooldown audit | `scripts/dependency_audit.py` | **Missing** | `platform_ci.supply_chain` (`PRD-0002`) |
| SpecOps graph & PR gate | **Missing** | `scripts/specops_guard.py` | `platform_ci.specops_guard` (`PRD-0003`) |
| Mutmut score gate | `scripts/check_mutation_score.py` | Identical copy | `platform_ci.specops_guard` (`PRD-0003`) |
| Branch protection | `scripts/verify_branch_protection.py` | Identical copy | `platform_ci.specops_guard` (`PRD-0003`) |
| IAM sim & `cdk diff` | `scripts/simulate_deploy_iam.py` (no resource ARNs, no S3) | `scripts/simulate_deploy_iam.py` (+ `default_action_resources`, S3 actions, hardcoded movie-ranking names) | `platform_ci.aws_preflight` (`PRD-0004`, parameterized) |
| HTTP smoke check | `scripts/smoke_check.py` (`/healthz`, JWKS, OIDC discovery, portal HTML) | `scripts/smoke_check.py` (`/healthz?check_db=true`, SPA HTML) | `platform_ci.scaffold` (`PRD-0007`, stdlib `platform-ci smoke-check`) |
| Lambda container/zip smoke | `scripts/lambda_smoke.py` (`/healthz`, OIDC, `--zip` size budget) | `scripts/lambda_smoke.py` (`/healthz`) | `platform_ci.scaffold` (`PRD-0007`, `platform-ci lambda-smoke` + `actions/verify-lambda-container/lambda_smoke.py`) |
| Static Diataxis docs builder | `scripts/build_docs.py` (+ optional `openapi.json` export) | `scripts/build_docs.py` (GFM tables + Diataxis nav + `openapi.json` copy) | `platform_ci.scaffold` (`PRD-0007`, stdlib `platform-ci build-docs`) |
| Git hooks & installer | `scripts/install_hooks.sh` (`--repo`, `--check`, `git rev-parse --git-path hooks`) + `hooks/{pre-commit,pre-push}` | `scripts/install_hooks.sh` + `hooks/{pre-commit,commit-msg,pre-push}` | `platform_ci.scaffold` (`PRD-0006`, `platform-ci hooks install [--repo] [--check]`) |

---

## 3. Verified Immutable Pins (Baseline as of 2026-12-21)

### GitHub Actions (40-char SHAs)
- `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7`
- `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7` (`python-version: "3.13"`)
- `actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7` (`node-version: "22"`)
- `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2` (`version: "0.9.26"`)
- `dorny/paths-filter@ceb8a2b8f2d89434be7ff52d3de7ec3738c5cc9d # v4`
- `aws-actions/configure-aws-credentials@789683517d297d8e6dae7a179e3ab5483a61a739 # v6`
- `docker/setup-qemu-action@99012661954931238ded8c8b007157a8430204e1 # v4`
- `actions/configure-pages@45bfe0192ca1faeb007ade9deae92b16b8254a0d # v6`
- `actions/upload-pages-artifact@184611a949513b20f61dfa428290541c8711cfdf # v5`
- `actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346 # v5`

### Container Images (`@sha256:` Digests)
- `public.ecr.aws/lambda/python:3.13@sha256:52dd585ea7dcaf2f13d7fc3c8413472c9afac1747dd56177e37bdaa94852c23a`
- `ghcr.io/astral-sh/uv:0.9.26@sha256:9a23023be68b2ed09750ae636228e903a54a05ea56ed03a934d00fe9fbeded4b`
- `postgres:16@sha256:ecbbbb0453093dc78b6b392958709fe7a7c631c1e860f0123ef4938c2c5246ea`
- `aquasec/trivy:0.58.2@sha256:665030f4d33a82c1e8d9d5e0453365842236723c1ee5cc3becca698268e66a56`

---

## 4. Consumer Repo Integration Pattern

Downstream service repos (`identity-service`, `movie-ranking-v2`, `platform-cdk`, Project #3) pull `platform-ci` strictly in `[dependency-groups] dev`:

```toml
[dependency-groups]
dev = ["platform-ci"]

[tool.uv.sources]
platform-ci = { git = "https://github.com/srmccray/platform-ci.git", rev = "<40-char-sha>" }

[tool.platform_ci.invariants]
source_roots = ["src", "tests", "scripts", "alembic", "web", "infra"]
grandfathered = ["web/src/api/schema.generated.ts"]
bc_names = ["core", "composition", "catalog", "library", "analytics", "imports"]

[tool.platform_ci.supply_chain]
node_dirs = ["infra", "web"]
cdn_html_globs = ["web/index.html"]
```

Caller workflows reference `srmccray/platform-ci/.github/workflows/reusable-*.yml@<40-char-sha>`.

---

## 5. Explicit Service-Specific Boundary — What Stays Per-Repo

The following scripts are intentionally **not** extracted into `platform-ci` because they import service-specific FastAPI/SQLAlchemy/domain internals or manage one-off data/credential operations:

- `scripts/export_openapi.py`: Imports the service's own FastAPI `composition` module to emit `openapi.json`.
- `scripts/dev.py` & `scripts/e2e_harness.py`: Local Postgres/sandbox orchestration and Playwright test fixtures tailored to each service's schema and seeded users.

> **Cutover Status**:
> - `movie-ranking-v2` completed full migration onto `@be25ed6e168eb668d8fd13c7ffd61c9ea1b5992d` in Milestone 17 (`PRs #162–#165`), retiring 13 duplicate guardrail/deploy/hook scripts (`scripts/ci_invariants.py`, `supply_chain_invariants.py`, `specops_guard.py`, `verify_branch_protection.py`, `lambda_smoke.py`, `simulate_deploy_iam.py`, `smoke_check.py`, `build_docs.py`, `check_mutation_score.py`, `install_hooks.sh`, and `scripts/hooks/*`) plus `.github/actions/setup-python-uv`.
> - `identity-service` completed full migration onto `@b2efc88ccc51e84ec4ea8f92c25a4ccdb97d3c6a` in Milestone 6 (`PRs #42–#46`), retiring 13 local scripts/hooks (`ci_invariants.py`, `supply_chain_invariants.py`, `dependency_audit.py`, `verify_branch_protection.py`, `lambda_smoke.py`, `simulate_deploy_iam.py`, `smoke_check.py`, `build_docs.py`, `check_mutation_score.py`, `install_hooks.sh`, and `scripts/hooks/*`) and delegating all operational workflows while preserving all 3 required status checks.
- `scripts/bootstrap_ssm.py`: Service-specific SSM Parameter Store keys and secrets layout.
- Domain data & key scripts (`migrate_v1_to_v2.py`, `export_v1_ratings.py`, `register_oidc_client.py`, `rotate_signing_key.py`, `seed_clients.py`): Business-domain operations owned by `movie-ranking-v2` and `identity-service`.
