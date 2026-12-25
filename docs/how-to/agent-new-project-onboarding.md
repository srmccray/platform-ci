# How-To: AI Agent Playbook — Spin Up a New Polyrepo Project

> **Full-Stack Serverless Services (`Project #4+`):** Create the repository from **`srmccray/project-template`** on GitHub and run `uv run python scripts/init_project.py --name <my-service> --json` (`ADR-0017`). `project-template` comes pre-wired with SHA-pinned `platform-ci`, `@srmccray/platform-cdk`, `identity-client` (`0.4.0` Cookie BFF + `viewerGate`), React/Vite, Alembic, and CI/CD. Use the manual steps below only for non-template / library repositories (`Archetype C`).

---

## 1. Choose Your Consumer Archetype

| Archetype | Reference Repo | Key Settings |
|---|---|---|
| **A: FastAPI + Built SPA + CDK** | `movie-ranking-v2` | `static-dir: "web"`, `static-build-cmd: "npm run build"`, `git_sha_packages = ["platform-ci", "identity-client"]`, `check-db-mode: "daily-hour"` |
| **B: FastAPI + Zero-Build Static UI / UV Workspace + CDK** | `identity-service` | `static-dir: "portal"`, `static-build-cmd: ""`, `static-exclude-args: '--exclude "tests/*" --exclude "*.md"'`, `check-oidc: true`, workspace `--no-emit-workspace` |
| **C: Shared CDK / Node Construct Library** | `platform-cdk` | `node_dirs = ["."]`, `source_roots = ["lib", "test"]`, `ci.yml` + `dependency-audit.yml` (no serverless deploy) |

---

## 2. Step-by-Step Onboarding Sequence

### Step 1: Resolve Upstream 40-Char SHAs (`ADR-0014`, `ADR-0015`)

Never use branch names (`@main`) or mutable tags (`@v1`). Always resolve full 40-char commit SHAs:

```bash
PLATFORM_CI_SHA=$(gh api repos/srmccray/platform-ci/commits/main --jq .sha)
# Optional if consuming OIDC SDK or shared CDK constructs:
IDENTITY_CLIENT_SHA=$(gh api repos/srmccray/identity-service/commits/main --jq .sha)
PLATFORM_CDK_SHA=$(gh api repos/srmccray/platform-cdk/commits/main --jq .sha)
```

### Step 2: Configure `pyproject.toml` (Dev-Only `platform-ci`)

Place `"platform-ci"` **strictly** in `[dependency-groups] dev` (`ADR-0013`), never in `[project].dependencies`:

```toml
[project]
name = "my-service"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
  "fastapi==...",
  # Pin runtime deps explicitly; optional:
  # "identity-client",
]

[dependency-groups]
dev = [
  "platform-ci",
  "pytest==...",
  "hypothesis==...",
  "mutmut==...",
  "mypy==...",
  "pip-audit==...",
  "ruff==...",
]

[tool.uv.sources]
platform-ci = { git = "https://github.com/srmccray/platform-ci.git", rev = "<PLATFORM_CI_SHA>" }
# identity-client = { git = "https://github.com/srmccray/identity-service.git", subdirectory = "packages/identity-client", rev = "<IDENTITY_CLIENT_SHA>" }

[tool.mutmut]
paths_to_mutate = ["src/"]
tests_dir = ["tests/"]

[tool.platform_ci.invariants]
source_roots = ["src", "tests", "scripts", "alembic", "web", "infra"]
bc_names = ["core", "composition", "catalog"]
css_styles_dir = "web/src/styles"

[tool.platform_ci.invariants.allowed_bc_deps]
core = []
catalog = ["core"]
composition = ["core", "catalog"]

[tool.platform_ci.supply_chain]
node_dirs = ["infra", "web"]
cdn_html_globs = ["web/index.html"]
git_sha_packages = ["platform-ci"]

[tool.platform_ci.aws]
region = "us-east-1"
stack_prefix = "MyServiceStack"
ssm_prefix = "my-service/prod"
function_name = "my-service-api"
ecr_repo_name = "my-service-api"
bucket_prefix = "myservicestack"

[tool.platform_ci.branch_protection]
repo = "srmccray/my-service"
branch = "main"
required_checks = ["SpecOps, Supply-Chain & Test Gate"]
```

Lock dependencies and verify `platform-ci` is absent from runtime exports:

```bash
uv lock && uv sync --locked
! uv export --frozen --no-dev --no-editable --no-emit-workspace | grep -i platform-ci
```

### Step 3: Scaffold Files & Install Worktree-Safe Git Hooks

```bash
uv run platform-ci bootstrap \
  --dir . \
  --ci-sha "$PLATFORM_CI_SHA" \
  --service-name my-service \
  --stack-name MyServiceStack

uv run platform-ci hooks install --repo .
uv run platform-ci hooks install --repo . --check
```

Note: Inside `.worktrees/<task-id>` sandboxes, `hooks install` resolves the shared git common hooks directory via `git rev-parse --git-path hooks`.

### Step 4: Choose Your ARM64 Lambda `Dockerfile` Pattern

- **Pattern A (Standard Service + Optional Git-SHA Dependency)**:
  ```dockerfile
  RUN uv export --frozen --no-dev --no-hashes -o /tmp/raw.txt \
      && grep -v "git+https://" /tmp/raw.txt > /tmp/pypi.txt || true \
      && uv export --frozen --no-dev -o /tmp/locked.txt \
      && grep -F -f <(cut -d' ' -f1 /tmp/pypi.txt) /tmp/locked.txt > /tmp/pypi-hashed.txt || true \
      && uv pip install --python /var/lang/bin/python3 --target /opt/deps --require-hashes -r /tmp/pypi-hashed.txt \
      && uv pip install --python /var/lang/bin/python3 --target /opt/deps --no-deps \
         "identity-client @ git+https://github.com/srmccray/identity-service.git@<IDENTITY_CLIENT_SHA>#subdirectory=packages/identity-client"
  ```
- **Pattern B (UV Workspace Package in `packages/<pkg>`)**:
  ```dockerfile
  RUN uv export --frozen --no-dev --no-editable --no-emit-workspace -o requirements.txt \
      && uv pip install --python /var/lang/bin/python3 --target /opt/deps --require-hashes -r requirements.txt \
      && uv pip install --python /var/lang/bin/python3 --target /opt/deps --no-deps ./packages/<pkg>
  ```

### Step 5: Wire `ci.yml`, GitHub Settings & Branch Protection

1. Keep every required branch-protection check name owned by `.github/workflows/ci.yml` (using `actions/setup-toolchain`, `actions/verify-cdk`, and `actions/verify-lambda-container`), while keeping `.github/workflows/{deploy,canary,deploy-pages,mutation,dependency-audit}.yml` as thin SHA-pinned callers to `reusable-*.yml`.
2. In GitHub repository settings:
   - Set secret `AWS_DEPLOY_ROLE_ARN` (and optional read-only `AWS_PREFLIGHT_ROLE_ARN` for PR `cdk diff` + IAM simulation).
   - Set variables `ENABLE_CDK_DEPLOY=true` and `ENABLE_SMOKE_CHECK=true`.
   - Enable GitHub Pages with `build_type: workflow` when using `reusable-deploy-pages.yml`.
3. Apply branch protection:
   ```bash
   uv run platform-ci branch-protection --apply
   uv run platform-ci branch-protection --check
   ```

---

## 3. Battle-Tested Guardrails & Pitfalls for Agents

1. **Cross-File SHA Sync (`git_sha_packages`)**: Any package listed in `git_sha_packages` must share the exact same 40-char SHA across `pyproject.toml`, `uv.lock`, `Dockerfile`, and `.github/workflows/*.yml`. Check `uv run platform-ci supply-chain` before committing.
2. **GitHub `workflow_call` `concurrency` & `permissions`**:
   - Put top-level `concurrency:` **only** in the consumer caller workflow (reusable workflows intentionally omit top-level `concurrency:`).
   - Declare required `permissions:` (`pages: write`, `id-token: write`, `pull-requests: read`) in the caller workflow.
   - Set `static-build-cmd: ""` when deploying a zero-build static folder (like vanilla JS/HTML).
3. **Neon Scale-to-Zero Database Cost Hygiene**: When using Neon serverless Postgres, set `check-db-mode: "daily-hour"` (e.g., `check-db-hour-utc: "14"`) on `reusable-canary.yml` so frequent HTTP probes do not wake Neon compute every 15–60 minutes.
4. **SpecOps Branch & Commit Discipline (`ADR-0005`)**:
   - Never modify `docs/project/backlog/` on `feat/*` or `task/*` branches; transition tasks only on `main`, `chore/*`, or `sync/*`.
   - Non-`docs/` PRs and commits must include `SpecOps-Task: TASK-XXXX` pointing to an active `status: Refined` task.
5. **Upstream-First Changes (`ADR-0015`)**: If a new project needs a new `platform-ci` CLI flag or reusable workflow input, land it on `srmccray/platform-ci` `main` first, wait for `CI Quality Gate (platform-ci)` to pass, and then pin the resulting 40-char commit SHA in the consumer repo.

See [Workflows, Actions & Config Reference](../reference/workflows-and-config.md) and [CLI Reference](../reference/cli.md) for all flags and inputs.
