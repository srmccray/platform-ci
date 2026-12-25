# How-To: Bootstrap Governance on a Non-Template Repository

For **new full-stack serverless services (`Project #4+`)**, start from [`srmccray/project-template`](https://github.com/srmccray/project-template) and run `uv run python scripts/init_project.py --name <slug>` instead of this command (`ADR-0017`). Use `platform-ci bootstrap` when adding governance workflows (`bump-pins.yml`, `update-pin-prs.yml`, `mutation.yml`, `deploy-pages.yml`, `dependency-audit.yml`), `dependabot.yml`, and `AGENTS.md` invariants to a library, construct package, or non-template repository.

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

`bootstrap` manages these 7 governance files (`ADR-0017`):

- `.github/dependabot.yml` with `open-pull-requests-limit: 0` (`ADR-0014`)
- `.github/workflows/bump-pins.yml` and `update-pin-prs.yml` (`ADR-0016`)
- `.github/workflows/mutation.yml`, `deploy-pages.yml`, and `dependency-audit.yml`
- `AGENTS.md` custom invariants block (`<!-- BEGIN CUSTOM INVARIANTS -->` ... `<!-- END CUSTOM INVARIANTS -->`), merging `platform-ci` rules (`ADR-0013`–`ADR-0016`) idempotently without overwriting consumer rules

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
