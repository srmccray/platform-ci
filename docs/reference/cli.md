# CLI Reference

`platform-ci` provides a pure-stdlib Python 3.13 CLI (`uv run platform-ci <subcommand>`) alongside `spec-ops` for PMaC lifecycle automation.

---

## `platform-ci` Subcommands

| Subcommand | Key Flags | Description |
|---|---|---|
| `invariants` | `[--repo-root DIR] [--all] [--files] [--ddd] [--dag] [--ids] [--registries] [--links] [--css] [--secrets] [--strict-warnings] [--json]` | Enforce `<500` line limits, DDD domain purity, `[tool.mutmut] only_mutate` sync, BC DAG acyclicity, PMaC IDs/registries/PRIORITY.md, Markdown links, CSS `var(--token)`, and secrets |
| `supply-chain` | `[--repo-root DIR] [--actions] [--containers] [--node] [--git-sha] [--uvx] [--cdn] [--json]` | Verify 40-char Action SHAs, `@sha256:` image digests, `--require-hashes` wheels, exact npm pins, Git-SHA sync, zero bare `uvx`, and zero external CDNs |
| `dependency-audit` | `[--cooldown-days N] [--package-manager {all,uv,npm}] [--emergency-cve ID] [--now ISO] [--json]` | Compute UTC `>= 7 day` release-age cooldown cutoff and emit read-only `uv`/`npm` refresh commands |
| `specops-guard` | `[--repo-root DIR] [--check-graph] [--no-require-prs] [--verify-commit-msg FILE] [--verify-pr] [--base-ref REF] [--json]` | Verify Persona -> PRD -> Story -> Task -> ADR bidirectional graph and active `Refined` `SpecOps-Task:` trailers |
| `mutation-gate` | `[--results-file FILE] [--min-score PCT] [--require-mutants] [--json]` | Parse `mutmut results` (counting `timeout` as killed) and enforce `>= 80%` mutant kill threshold |
| `branch-protection` | `[--repo-root DIR] [--repo OWNER/REPO] [--branch NAME] [--required-check NAME] [--check] [--apply] [--json]` | Inspect or apply GitHub branch protection required status checks and `enforce_admins` via `gh api` |
| `aws-preflight` | `[--repo-root DIR] [--check-diff-file FILE] [--fail-on-replacement] [--role-arn ARN] [--region R] [--stack-prefix P] [--ssm-prefix P] [--function-name F] [--ecr-repo-name E] [--bucket-prefix B] [--json]` | Detect destructive `cdk diff` replacements (ignoring `AWS::Lambda::Version`) and run lazy-`boto3` resource-scoped IAM simulation |
| `smoke-check` | `--base-url URL [--check-db] [--no-spa] [--check-oidc] [--retries N] [--retry-delay S] [--timeout S] [--json]` | Run stdlib `urllib.request` post-deploy checks on `/healthz`, root HTML, and optional OIDC/JWKS endpoints |
| `lambda-smoke` | `[--handler-module MOD:FN] [--zip PATH] [--max-zip-mb MB] [--check-db] [--check-oidc] [--json]` | Verify Lambda zip archive size budget and offline API Gateway v2 `/healthz` + OIDC handler invocation |
| `build-docs` | `[--docs-dir DIR] [--out DIR] [--base-url PREFIX] [--site-title TITLE] [--openapi-file FILE]` | Compile Diataxis Markdown (GFM tables, fenced code, rewritten `.html` links, optional `openapi.json`) to static HTML |
| `hooks` | `[install] [--repo DIR] [--check] [--json]` | Install or verify worktree-safe POSIX `pre-commit`, `commit-msg`, and `pre-push` hooks using `git rev-parse --git-path hooks` |
| `bootstrap` | `--dir DIR --ci-sha SHA40 [--service-name NAME] [--stack-name STACK] [--check] [--dry-run] [--force] [--json]` | Generate or verify `.github/dependabot.yml`, thin SHA-pinned workflow callers, `AGENTS.md` custom invariants, `scripts/hooks/*`, and ARM64 `Dockerfile` |

---

## `spec-ops` Lifecycle Commands

Core PMaC commands used alongside `platform-ci` (run `uv run spec-ops --help` for full subcommand flags):

- `spec-ops health [--architecture] [--security]`: File length limits, numbering uniqueness, BC DAG, and worktree secret scan.
- `spec-ops schema check` & `spec-ops trace --verify`: Validate schema v2.0 frontmatter and 100% graph connectivity.
- `spec-ops worktree start <TASK_ID>` & `spec-ops worktree finish --task-id <TASK_ID>`: Provision isolated worktrees and squash-merge under `MERGE_LOCK`.
- `spec-ops test audit-anti-mock`: Verify zero private mock backdoors across `tests/`.
- `spec-ops docs build`: Compile SpecOps Diataxis documentation and 2D visualizer.

See [Workflows, Actions & Config Reference](workflows-and-config.md) for `pyproject.toml` configuration and GitHub Actions contracts.
