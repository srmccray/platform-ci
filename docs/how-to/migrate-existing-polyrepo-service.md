# How-To: Migrate an Existing Polyrepo Service

This runbook documents the staged cutover of `movie-ranking-v2` (first), `identity-service` (second), and `platform-cdk` onto `platform-ci`, preserving branch-protection check names, zero-downtime Lambda `live` alias rollbacks, and `ADR-0013` runtime purity.

---

## Staged Cutover Order (`ADR-0015`)

1. **Tag & record the release SHA in `platform-ci`** (`git rev-parse HEAD` on `main`).
2. **Cut over `movie-ranking-v2` first**: validate SPA S3 two-tier caching, empty-bucket bootstrap, Postgres/Alembic SSM migrations (`DATABASE_URL_UNPOOLED`), and `specops-guard --verify-pr`.
3. **Cut over `identity-service` second**: validate OIDC/JWKS smoke checks (`--check-oidc`), `identity-client` wheel/Git-SHA pins, and portal S3 sync (`--static-exclude-args`).
4. **Cut over `platform-cdk`**: configure `node_dirs = ["."]` in `[tool.platform_ci.supply_chain]` and adopt `platform-ci invariants --all` + `supply-chain`.

---

## Consumer `pyproject.toml` Profiles

### `movie-ranking-v2`

```toml
[tool.platform_ci.invariants]
source_roots = ["src", "tests", "scripts", "alembic", "web", "infra"]
grandfathered = ["web/src/api/schema.generated.ts"]
bc_names = ["core", "composition", "catalog", "library", "analytics", "imports"]
css_styles_dir = "web/src/styles"

[tool.platform_ci.supply_chain]
node_dirs = ["infra", "web"]
cdn_html_globs = ["web/index.html"]
git_sha_packages = ["identity-client"]

[tool.platform_ci.aws]
stack_prefix = "MovieRankingV2Stack"
ssm_prefix = "movie-ranking-v2/prod"
function_name = "movie-ranking-v2-api"
ecr_repo_name = "movie-ranking-v2-api"
bucket_prefix = "movierankingv2stack"
```

### `identity-service`

```toml
[tool.platform_ci.invariants]
source_roots = ["src", "packages", "portal", "infra", "scripts"]
bc_names = ["core", "audit", "identity", "authn", "authz", "tenants", "composition", "devkit"]
css_styles_dir = "portal/assets"

[tool.platform_ci.invariants.allowed_bc_deps]
core = []
audit = ["core"]
identity = ["core", "audit"]
authn = ["core", "audit", "identity"]
authz = ["core", "audit", "identity"]
tenants = ["core", "audit", "identity"]
composition = ["core", "audit", "identity", "authn", "authz", "tenants"]
devkit = ["core", "identity", "authn", "composition"]

[tool.platform_ci.supply_chain]
node_dirs = ["infra"]
cdn_html_globs = ["portal/**/*.html"]
git_sha_packages = ["platform-ci"]

[tool.platform_ci.specops_guard]
require_prs_on_complete = false

[tool.platform_ci.aws]
region = "us-east-1"
stack_prefix = "IdentityServiceStack"
ssm_prefix = "/identity-service/prod"
function_name = "identity-service-api-img"
ecr_repo_name = "identity-service-api"
bucket_prefix = "identityservicestack"

[tool.platform_ci.branch_protection]
repo = "srmccray/identity-service"
branch = "main"
required_checks = [
  "SpecOps Invariant & Health Check",
  "Test & SpecOps Gate",
  "PostgreSQL Alembic Migration Gate",
]
```

---

## What Stays Per-Repo

Keep service-specific scripts in each consumer repo (they import service internals or manage per-service data/keys):

- `scripts/export_openapi.py`
- `scripts/dev.py` & `scripts/e2e_harness.py`
- `scripts/bootstrap_ssm.py`
- Domain scripts (`migrate_v1_to_v2.py`, `export_v1_ratings.py`, `register_oidc_client.py`, `rotate_signing_key.py`, `seed_clients.py`)

---

## Upstream-First SHA Bump & Cooldown Workflow (`ADR-0014`, `ADR-0015`)

1. Land workflow/CLI changes in `platform-ci` `main` first and obtain the new 40-char commit SHA.
2. In the consumer repo, update `[tool.uv.sources] platform-ci = { ..., rev = "<new-40-sha>" }`, run `uv lock`, and update caller `uses: srmccray/platform-ci/.github/workflows/reusable-*.yml@<new-40-sha>` (or re-run `platform-ci bootstrap --force --ci-sha <new-40-sha>`).
3. For periodic dependency updates, run `uv run platform-ci dependency-audit --cooldown-days 7 --json` to generate `uv lock --upgrade --exclude-newer <utc_cutoff>` commands.

---

## Verified Cutover Reference: `movie-ranking-v2` (Milestone 17)

- **Pinned Release SHA**: `be25ed6e168eb668d8fd13c7ffd61c9ea1b5992d` (PRs `#162`–`#165`).

## Verified Cutover Reference: `identity-service` (Milestone 6)

- **Pinned Release SHA**: `b2efc88ccc51e84ec4ea8f92c25a4ccdb97d3c6a` (PRs `#42`–`#46`).
- **Scope**: Retired 13 local scripts/hooks (`ci_invariants.py`, `supply_chain_invariants.py`, `dependency_audit.py`, `verify_branch_protection.py`, `lambda_smoke.py`, `simulate_deploy_iam.py`, `smoke_check.py`, `build_docs.py`, `check_mutation_score.py`, `install_hooks.sh`, and `scripts/hooks/*`), relocated `Test & SpecOps Gate` + `PostgreSQL Alembic Migration Gate` into `ci.yml`, migrated `deploy`, `canary`, `deploy-pages`, `mutation`, and `dependency-audit` workflows to SHA-pinned reusable workflows, and verified live `https://auth.stephenmccray.com` (`/healthz?check_db=true`, `/`, `/.well-known/jwks.json`, `/.well-known/openid-configuration`).
- **Zero-Runtime-Bloat Check (`ADR-0013`)**: `uv export --frozen --no-dev --no-editable` excludes `platform-ci`, keeping the production Lambda container free of CI dependencies.
- **Container `ENV APP_ENV=production` Override**: `lambda_smoke.py --default-test-env` and `--env` unconditionally assign `os.environ` inside the smoke container so images baking `ENV APP_ENV=production` smoke-test cleanly against in-memory SQLite.
- **Live Verification**: Post-merge `deploy.yml` (CDK, SSM Alembic migrations, S3 SPA sync, ARM64 Lambda push + `live` alias promotion, CloudFront invalidation) and `canary.yml` passed, and `uv run platform-ci smoke-check --base-url https://movies.stephenmccray.com --check-db` returned HTTP `200` on `/healthz?check_db=true` and `/`.
