# How-To: Bootstrap a New Polyrepo Service

This recipe walks through provisioning a new `srmccray` serverless service (such as Project #3) onto SHA-pinned `platform-ci` without copying boilerplate CI scripts.

## 1. Add `platform-ci` as a Dev-Only Dependency

Keep runtime images slim (`ADR-0013`) by placing `platform-ci` strictly in `[dependency-groups] dev`:

```toml
[dependency-groups]
dev = ["platform-ci"]

[tool.uv.sources]
platform-ci = { git = "https://github.com/srmccray/platform-ci.git", rev = "<40-char-platform-ci-sha>" }
```

Run `uv lock && uv sync --locked`.

## 2. Generate Scaffolding with `platform-ci bootstrap`

```bash
uv run platform-ci bootstrap \
  --dir . \
  --ci-sha <40-char-platform-ci-sha> \
  --service-name my-service \
  --stack-name MyServiceStack
```

This generates:

- `.github/dependabot.yml` with `open-pull-requests-limit: 0` (`ADR-0014`)
- `.github/workflows/ci.yml` and thin SHA-pinned callers (`deploy.yml` `<= 55` lines; `mutation.yml`, `canary.yml`, `deploy-pages.yml`, `dependency-audit.yml` `<= 35` lines)
- Digest-pinned ARM64 Lambda `Dockerfile`
- `scripts/hooks/{pre-commit,commit-msg,pre-push}` and `AGENTS.md` custom invariants block

Verify zero drift any time with `--check`:

```bash
uv run platform-ci bootstrap --dir . --ci-sha <40-char-platform-ci-sha> --service-name my-service --stack-name MyServiceStack --check
```

## 3. Install Worktree-Safe Git Hooks

```bash
uv run platform-ci hooks install --repo .
uv run platform-ci hooks install --repo . --check
```

## 4. Pair with `platform-cdk`

Reference `platform-cdk` constructs in `infra/package.json` using an exact 40-char Git SHA (`git+https://github.com/srmccray/platform-cdk.git#<40-char-sha>`), then verify locally:

```bash
uv run platform-ci invariants --all
uv run platform-ci supply-chain
```
