# How-To: Bootstrap a New Polyrepo Service

This recipe walks through provisioning a new `srmccray` serverless service (`Project #3+`) onto SHA-pinned `platform-ci` without copying boilerplate CI scripts. For the complete agent checklist, archetypes, and `Dockerfile` patterns, see the [AI Agent Playbook](agent-new-project-onboarding.md).

## 1. Add `platform-ci` as a Dev-Only Dependency

Keep runtime images slim (`ADR-0013`) by placing `platform-ci` strictly in `[dependency-groups] dev`:

```toml
[dependency-groups]
dev = ["platform-ci"]

[tool.uv.sources]
platform-ci = { git = "https://github.com/srmccray/platform-ci.git", rev = "<40-char-platform-ci-sha>" }
```

Run `uv lock && uv sync --locked`, then verify runtime exports exclude `platform-ci`:

```bash
! uv export --frozen --no-dev --no-editable --no-emit-workspace | grep -i platform-ci
```

## 2. Generate Scaffolding with `platform-ci bootstrap`

```bash
uv run platform-ci bootstrap \
  --dir . \
  --ci-sha <40-char-platform-ci-sha> \
  --service-name my-service \
  --stack-name MyServiceStack
```

Use `--dry-run` to preview changes without writing to disk, `--check` to fail CI/preflight on template drift, and `--force` to overwrite drifted files when upgrading `--ci-sha`:

```bash
uv run platform-ci bootstrap --dir . --ci-sha <40-char-platform-ci-sha> --service-name my-service --stack-name MyServiceStack --dry-run
uv run platform-ci bootstrap --dir . --ci-sha <40-char-platform-ci-sha> --service-name my-service --stack-name MyServiceStack --check
```

`bootstrap` manages these 10 files:

- `.github/dependabot.yml` with `open-pull-requests-limit: 0` (`ADR-0014`)
- `.github/workflows/ci.yml` plus thin SHA-pinned callers: `deploy.yml`, `mutation.yml`, `canary.yml`, `deploy-pages.yml`, and `dependency-audit.yml`
- Digest-pinned ARM64 Lambda `Dockerfile`
- `scripts/hooks/pre-commit`, `scripts/hooks/commit-msg`, and `scripts/hooks/pre-push`
- `AGENTS.md` custom invariants block (`<!-- BEGIN CUSTOM INVARIANTS -->` ... `<!-- END CUSTOM INVARIANTS -->`)

## 3. Install Worktree-Safe Git Hooks

```bash
uv run platform-ci hooks install --repo .
uv run platform-ci hooks install --repo . --check
```

## 4. Pair with `platform-cdk` & Verify Locally

Reference `platform-cdk` constructs in `infra/package.json` using an exact 40-char Git SHA (`git+https://github.com/srmccray/platform-cdk.git#<40-char-sha>`), then verify locally:

```bash
uv run platform-ci invariants --all
uv run platform-ci supply-chain
```
