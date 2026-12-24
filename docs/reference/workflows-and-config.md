# Workflows, Composite Actions & Configuration Reference

## Consumer `pyproject.toml` Configuration

Configure `platform-ci` strictly in `[dependency-groups] dev` (`ADR-0013`) and customize repo-specific paths under `[tool.platform_ci.*]`:

```toml
[dependency-groups]
dev = ["platform-ci"]

[tool.uv.sources]
platform-ci = { git = "https://github.com/srmccray/platform-ci.git", rev = "<40-char-sha>" }

[tool.platform_ci.invariants]
source_roots = ["src", "tests", "scripts", "alembic", "web", "infra"]
grandfathered = ["web/src/api/schema.generated.ts"]
bc_names = ["core", "composition", "catalog", "library"]
css_styles_dir = "web/src/styles"

[tool.platform_ci.supply_chain]
node_dirs = ["infra", "web"]
cdn_html_globs = ["web/index.html"]
git_sha_packages = ["identity-client"]

[tool.platform_ci.aws]
region = "us-east-1"
stack_prefix = "ServiceStack"
ssm_prefix = "service/prod"
function_name = "service-api"
ecr_repo_name = "service-api"
bucket_prefix = "servicestack"

[tool.platform_ci.branch_protection]
repo = "srmccray/my-service"
branch = "main"
required_checks = ["SpecOps, Supply-Chain & Test Gate"]
```

---

## Composite Actions (`actions/*`)

- `actions/setup-toolchain/action.yml`: Installs SHA-pinned `uv` (`0.9.26`), Python (`3.13`), optional Node.js (`22`), and runs `uv sync --locked`.
- `actions/verify-lambda-container/action.yml`: Sets up QEMU ARM64, builds with `--provenance=false`, runs standalone stdlib `lambda_smoke.py`, and scans with digest-pinned `aquasec/trivy:0.58.2@sha256:...`.
- `actions/verify-cdk/action.yml`: Runs `npm ci --ignore-scripts`, `npm audit --audit-level=high`, tests, and `npx cdk synth --quiet`.

---

## Reusable Workflows (`.github/workflows/reusable-*.yml`)

| Workflow | Purpose | Required Inputs / Secrets |
|---|---|---|
| `reusable-deploy-serverless.yml` | PR `aws-preflight`, path-filtered CDK deploy, SSM `DATABASE_URL_UNPOOLED` Alembic migrations, two-tier S3 cache sync + empty-bucket bootstrap, ARM64 ECR push, Lambda `live` alias promotion + rollback | `stack-name`, `ssm-prefix`, `function-name`, `ecr-repo-name`; secret `AWS_DEPLOY_ROLE_ARN` |
| `reusable-mutation.yml` | Runs `uv run mutmut run` and `platform-ci mutation-gate --require-mutants` | Optional `min-score` (`80`), `python-version` (`3.13`) |
| `reusable-canary.yml` | Scheduled synthetic HTTP smoke canary via `platform-ci smoke-check` | `base-url`; optional `enable-smoke-check`, `check-db`, `check-oidc`, `retries` |
| `reusable-deploy-pages.yml` | Compiles Diataxis docs (`platform-ci build-docs`) + optional OpenAPI export to GitHub Pages | `site-title`; optional `docs-dir`, `base-url`, `openapi-export-cmd`, `openapi-file` |
| `reusable-dependency-audit.yml` | Computes `>= 7 day` cooldown cutoff and runs read-only `pip-audit` + `npm audit` | Optional `cooldown-days` (`7`), `node-dirs` (`infra`) |
