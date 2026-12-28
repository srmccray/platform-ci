# Workflows, Composite Actions & Configuration Reference

Configure `platform-ci` strictly in `[dependency-groups] dev` (`ADR-0013`) and customize repository settings under `[tool.platform_ci.*]` in `pyproject.toml`.

---

## `[tool.platform_ci.*]` Configuration Schema

### `[tool.platform_ci.invariants]` (`InvariantsConfig`)

| Field | Default | Purpose |
|---|---|---|
| `source_roots` | `["src", "tests", "scripts", "alembic", "web", "portal", "infra", "packages"]` | Top-level directories scanned for line limits and hygiene |
| `source_exts` | `[".py", ".ts", ".tsx", ".js", ".mjs", ".css", ".html"]` | File extensions checked against `max_lines` / `warn_lines` |
| `ignore_dirs` | `["node_modules", ".cdk.out", "__pycache__", ".venv", ".git", "dist", "site", "mutants", ".worktrees"]` | Directory names skipped during file scans |
| `grandfathered` | `[]` | Relative file paths exempt from length limits |
| `max_lines` | `499` | Hard maximum lines per file (`ADR-0002`) |
| `warn_lines` | `400` | Proactive warning threshold |
| `bc_names` | `["core", "invariants", "supply_chain", "specops_guard", "aws_preflight", "scaffold", "cli"]` | Bounded contexts checked for DDD/DAG boundaries |
| `allowed_bc_deps` | `{}` | Mapping of `<bc> = ["dep_bc", ...]` enforcing DAG direction |
| `extra_domain_modules` | `[]` | Additional pure-domain Python module paths outside `bc_names` |
| `forbidden_domain_imports` | `["fastapi", "starlette", "sqlalchemy", "httpx", "boto3", "identity_client", "alembic"]` | Infrastructure packages banned from domain modules |
| `css_styles_dir` | `"web/src/styles"` | Directory scanned for undefined CSS `var(--token)` references |

### `[tool.platform_ci.supply_chain]` (`SupplyChainConfig`)

| Field | Default | Purpose |
|---|---|---|
| `node_dirs` | `["infra", "web"]` | Node directories requiring exact pins, `package-lock.json`, and `.npmrc` |
| `cdn_html_globs` | `["web/index.html", "portal/**/*.html"]` | HTML files scanned for external `<script>` / `<link>` CDN URLs |
| `git_sha_packages` | `[]` | Package names whose 40-char Git SHA must stay synced across `pyproject.toml`, `uv.lock`, `Dockerfile`, and workflows |

### `[tool.platform_ci.specops_guard]` (`SpecopsGuardConfig`)

| Field | Default | Purpose |
|---|---|---|
| `require_prs_on_complete` | `true` | Require `prs:` frontmatter entries on tasks in `docs/project/backlog/complete/` |
| `first_party_owners` | `[]` | GitHub owners (e.g. `["srmccray"]`) whose SHA-pin-only PRs pass `--verify-pr` without a `SpecOps-Task` trailer. A qualifying PR changes only lines that name `<owner>/<repo>`, and those lines differ only in 40-char SHAs and trailing `# <tag>` comments; `uv.lock`, `package-lock.json` and `docs/` are skipped. Empty disables the exemption (ADR-0016) |

### `[tool.platform_ci.release]` (`ReleaseConfig`)

| Key | Default | Description |
|---|---|---|
| `tag_prefix` | `"v"` | Release tag prefix (`identity-service` uses `"identity-client-v"`) |
| `path` | `""` | Only commits touching this path count toward a release (`"packages/identity-client"`) |
| `initial_version` | `"0.1.0"` | Version of the first release when no `<tag_prefix>X.Y.Z` tag exists yet |
| `consumers` | `[]` | `owner/name` repositories that receive a `first-party-release` dispatch after each tag |

### `[tool.platform_ci.hooks]` (`HooksConfig`)

| Field | Default | Purpose |
|---|---|---|
| `pre_push` | `["uv lock --check", "uv run ruff check src tests", "uv run mypy src", "uv run pytest"]` | Commands rendered, in order, into the `pre-push` hook by `platform-ci hooks install`; `hooks install --check` reports drift when they change. Non-Python repos override it (platform-cdk: `["uv lock --check", "npm test", "uv run pytest"]`). |

The `commit-msg` hook (`specops-guard --verify-commit-msg`) accepts a `SpecOps-Task` that is Refined in the working tree **or at `HEAD`**, and the `pre-commit` hook runs `specops-guard --check-graph --no-require-prs`, so the `spec-ops worktree finish` integration commit, which moves its own task to `complete/` before any PR number or commit SHA exists, passes. `--verify-pr` still requires the task to be Refined in the PR head, and CI (`specops-guard --check-graph`) still enforces `prs:` on `complete/` tasks when `require_prs_on_complete = true`.

Every generated hook clears the git variables that git sets for hooks (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR`, `GIT_INDEX_FILE`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_PREFIX`) before it runs anything other than git, so a `pre_push` command that creates its own repositories (for example a test suite run from a `spec-ops` worktree) cannot write to the consumer's `.git/config`. `pre-commit` reads the branch and staged files first, and `commit-msg` keeps `GIT_INDEX_FILE` so `git commit -a` is judged on its own index. Hooks installed before this change report drift under `hooks install --check`; re-run `platform-ci hooks install`.

### `[tool.platform_ci.aws]` (`AwsPreflightConfig`)

| Field | Default | Purpose |
|---|---|---|
| `region` | `"us-east-1"` | AWS region for IAM simulation and CLI calls |
| `stack_prefix` | `"ServiceStack"` | CloudFormation stack prefix (`aws-preflight`) |
| `ssm_prefix` | `"service/prod"` | SSM Parameter Store prefix for secret ARNs |
| `function_name` | `"service-api"` | Lambda function name for IAM resource scoping |
| `ecr_repo_name` | `"service-api"` | ECR repository name for IAM resource scoping |
| `bucket_prefix` | `"servicestack"` | Wildcard S3 bucket prefix fallback when `bucket_name` is empty |
| `bucket_name` | `""` | Exact live S3 bucket name override |
| `distribution_id` | `""` | Exact CloudFront distribution ID override |

### `[tool.platform_ci.branch_protection]` (`BranchProtectionConfig`)

| Field | Default | Purpose |
|---|---|---|
| `repo` | `""` | Target `owner/repo` slug (auto-detected when omitted) |
| `branch` | `"main"` | Protected target branch |
| `required_checks` | `["SpecOps Invariant & Health Check"]` | Required status check contexts verified/applied by `branch-protection` |

---

## Composite Actions (`actions/*`)

| Action | Inputs (with defaults) | Behavior |
|---|---|---|
| `actions/setup-toolchain` | `python-version` (`"3.13"`), `uv-version` (`"0.9.26"`), `setup-node` (`"false"`), `node-version` (`"22"`), `node-cache-dependency-path` (`""`), `working-directory` (`"."`), `sync` (`"true"`), `sync-args` (`"--locked"`) | Installs SHA-pinned `uv`, Python, optional Node.js with npm cache, and runs `uv sync` |
| `actions/verify-lambda-container` | `image-tag` (`"service-lambda:verify"`), `dockerfile` (`"Dockerfile"`), `context` (`"."`), `handler-module` (`"lambda_handler:handler"`), `use-qemu` (`"false"`), `python-bin` (`"/var/lang/bin/python3"`), `default-test-env` (`"true"`), `smoke-env` (`""`), `check-db` (`"false"`), `check-oidc` (`"false"`) | Optional QEMU setup, `docker build --platform linux/arm64 --provenance=false`, offline `lambda_smoke.py` invocation, and digest-pinned `aquasec/trivy` `CRITICAL` scan |
| `actions/verify-cdk` | `working-directory` (`"infra"`), `node-version` (`"22"`), `test-command` (`"npm test"`), `synth-command` (`"npx cdk synth --quiet"`) | Runs `npm ci --ignore-scripts`, `npm audit --audit-level=high`, unit tests, and offline `cdk synth` |

---

## Reusable Workflows (`.github/workflows/reusable-*.yml`)

Reusable workflows intentionally omit top-level `concurrency:` so callers own concurrency groups cleanly. Callers must declare the `permissions:` required by downstream steps (`id-token: write`, `pages: write`, `pull-requests: read`).

- **`reusable-deploy-serverless.yml`**
  - Required inputs: `stack-name`, `ssm-prefix`, `function-name`, `ecr-repo-name`
  - Optional inputs: `aws-region` (`us-east-1`), `bucket-output-key` (`SiteBucketName`), `lambda-output-key` (`LambdaFunctionName`), `distribution-output-key` (`DistributionId`), `ecr-uri-output-key` (`EcrRepositoryUri`), `url-output-key` (`DomainUrl`), `infra-dir` (`infra`), `static-dir` (`""`), `static-build-cmd` (`"npm run build"`, pass `""` for zero-build static folders), `static-exclude-args` (`""`), `static-revalidate-paths` (`""`; space-separated paths relative to the synced directory, AWS CLI globs allowed, such as `sw.js manifest.webmanifest icons/*`. They are left out of the immutable sync and uploaded with `Cache-Control: no-cache`, like `index.html`, for files that keep their names), `run-migrations` (`true`), `migrations-dir` (`"alembic"`; the directory whose changes trigger `alembic upgrade head`, e.g. `src/<pkg>/migrations`), `enable-cdk-deploy` (`"true"`), `enable-smoke-check` (`"true"`), `domain-name` (`""`), `hosted-zone-id` (`""`), `acm-certificate-arn` (`""`), `ses-source-email` (`""`), `alert-email` (`""`), `smoke-base-url` (`""`), `smoke-check-db` (`true`), `smoke-check-oidc` (`false`), `smoke-spa-expect-redirect` (`""`; set it to a sign-in path prefix for a gated SPA), `container-check-oidc` (`false`), `handler-module` (`"lambda_handler:handler"`), `smoke-env` (`""`), `runner` (`"ubuntu-24.04-arm"`)
  - Secrets: `AWS_DEPLOY_ROLE_ARN` (deploy + preflight fallback), `AWS_PREFLIGHT_ROLE_ARN` (optional dedicated read-only preflight role triggering IAM simulation)
- **`reusable-canary.yml`**
  - Required inputs: `base-url`
  - Optional inputs: `enable-smoke-check` (`"true"`), `check-db` (`true`), `check-db-mode` (`"always"` \| `"never"` \| `"daily-hour"`), `check-db-hour-utc` (`"14"`), `dispatch-check-db` (`true`), `check-oidc` (`false`), `smoke-spa-expect-redirect` (`""`), `retries` (`"3"`), `timeout` (`"20"`)
- **`reusable-deploy-pages.yml`**
  - Required inputs: `site-title`
  - Optional inputs: `docs-dir` (`docs`), `base-url` (`""`, defaults to `/<repo>/`), `openapi-export-cmd` (`""`), `openapi-file` (`""`)
- **`reusable-mutation.yml`**
  - Optional inputs: `min-score` (`"80"`), `python-version` (`"3.13"`)
- **`reusable-dependency-audit.yml`**
  - Optional inputs: `cooldown-days` (`"7"`), `node-dirs` (`infra`)
- **`reusable-bump-pins.yml`** (ADR-0016)
  - Required inputs: `repo`, `tag`, `sha` (from the `first-party-release` dispatch payload)
  - Optional inputs: `bump` (`patch`; `major` leaves auto-merge off), `merge-method` (`squash`), `base-branch` (`main`), `node-version` (`"22"`)
  - Secrets: `client-id`, `private-key` (GitHub App with contents, pull requests and workflows write)
  - Outputs: `pr-url` (empty when no pins changed)
  - Runs `bump-pins`, `uv lock` and `npm install --package-lock-only --ignore-scripts` as needed, then `supply-chain`. Force-pushes `platform-pins/<provider-name>` (rebuilt from `base-branch` on every run) and opens or updates its PR. Needs "Allow auto-merge" enabled on the repository
- **`reusable-update-pin-prs.yml`** (ADR-0016, TASK-0032)
  - Optional inputs: `base-branch` (`main`), `head-prefix` (`platform-pins/`)
  - Secrets: `client-id`, `private-key` (the same GitHub App as `reusable-bump-pins.yml`)
  - Call on `push` to `base-branch`. Runs `update-branch` on every open, same-repository PR whose head starts with `head-prefix` and that has auto-merge enabled, so strict "up to date" protection doesn't stall auto-merge. PRs without auto-merge (major bumps) are left alone. Already-current or conflicting PRs are reported as notices and never fail the run
- **`reusable-release.yml`** (ADR-0016)
  - Required inputs: `ref` (the green CI run's head SHA, e.g. `github.event.workflow_run.head_sha`)
  - Optional inputs: `tag-prefix` (`""`, uses config), `path` (`""`, uses config)
  - Secrets: `client-id`, `private-key` (optional GitHub App used to dispatch `first-party-release` with `{repo, tag, sha, bump}` to `consumers`; without them the tag and release are still published and a warning is printed)
  - Outputs: `tag` (empty when nothing released)
  - Caller permissions: `contents: write`. Callers own `concurrency` (use `cancel-in-progress: false`)
