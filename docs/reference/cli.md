# CLI Reference

`platform-ci` provides a pure-stdlib Python 3.13 CLI (`uv run platform-ci <subcommand>`) alongside `spec-ops` for PMaC lifecycle automation.

**Exit Codes & Output**:
- `0`: All requested checks/actions succeeded.
- `1`: One or more invariant, supply-chain, SpecOps, smoke, or preflight gates failed.
- `2`: Invalid CLI arguments (`argparse`).
- Every verification/scaffolding subcommand (except `build-docs`) supports `--json` for machine-readable output.

---

## `platform-ci` Subcommands

| Subcommand | Key Flags | Description |
|---|---|---|
| `invariants` | `[--repo-root DIR] [--all] [--file-limits] [--ddd] [--dag] [--ids] [--registries] [--links] [--css] [--secrets] [--strict-warnings] [--json]` | Enforce `<500` line limits, DDD domain purity, `[tool.mutmut] only_mutate` sync, BC DAG acyclicity, PMaC IDs/registries/`PRIORITY.md`, Markdown links, CSS `var(--token)`, and secrets |
| `supply-chain` | `[--repo-root DIR] [--json]` | Verify 40-char Action SHAs, `@sha256:` image digests, `--require-hashes` wheels, exact npm pins, `git_sha_packages` SHA sync, zero bare `uvx`, and zero external CDNs |
| `dependency-audit` | `[--repo-root DIR] [--cooldown-days N] [--allow-emergency-cve] [--run-audits] [--json]` | Compute UTC `>= 7 day` release-age cooldown cutoff, print read-only `uv`/`npm` refresh commands, and optionally run `pip-audit` + `npm audit` |
| `specops-guard` | `[--repo-root DIR] [--check-graph] [--no-require-prs] [--verify-commit-msg FILE] [--verify-pr] [--base-ref REF] [--first-party-owner OWNER ...] [--json]` | Verify Persona -> PRD -> Story -> Task -> ADR bidirectional graph and active `Refined` `SpecOps-Task:` trailers. With first-party owners set, `--verify-pr` also accepts trailer-less PRs that only move those owners' SHA pins (ADR-0016) |
| `mutation-gate` | `[--results-file FILE] [--min-score PCT] [--require-mutants] [--json]` | Parse `mutmut results` (counting `timeout` as killed) and enforce `>= 80%` mutant kill threshold |
| `branch-protection` | `[--repo-root DIR] [--repo OWNER/REPO] [--branch NAME] [--required-check NAME] [--check] [--apply] [--json]` | Inspect or apply GitHub branch protection required status checks and `enforce_admins` via `gh api` |
| `aws-preflight` | `[--repo-root DIR] [--check-diff-file FILE] [--fail-on-replacement] [--role-arn ARN] [--region R] [--stack-prefix P] [--ssm-prefix P] [--function-name F] [--ecr-repo-name E] [--bucket-prefix B] [--bucket-name NAME] [--distribution-id ID] [--json]` | Detect destructive `cdk diff` replacements (ignoring `AWS::Lambda::Version`) and run lazy-`boto3` resource-scoped IAM simulation. A diff file with no `Stack <name>` section (cdk diff never ran) is a `cdk-diff-missing` error, and fails `--fail-on-replacement` |
| `smoke-check` | `--base-url URL [--check-db] [--no-spa] [--spa-expect-redirect PATH_PREFIX] [--check-oidc] [--retries N] [--retry-delay S] [--timeout S] [--json]` | Run stdlib `urllib.request` post-deploy checks on `/healthz`, root HTML, and optional OIDC/JWKS endpoints. For a sign-in-gated SPA, `--spa-expect-redirect /api/v1/auth/resume` makes the root check pass only on an unfollowed `301`/`302`/`303`/`307`/`308` whose `Location` path starts with the prefix; a `200` fails, so a gate that disappears is caught |
| `lambda-smoke` | `[--handler-module MOD:FN / --handler MOD:FN] [--zip PATH] [--max-zip-mb MB] [--check-db] [--check-oidc] [--default-test-env] [--env K=V] [--json]` | Verify Lambda zip archive size budget and offline API Gateway v2 `/healthz` + OIDC handler invocation |
| `build-docs` | `[--docs-dir DIR] [--out DIR] [--base-url PREFIX] [--site-title TITLE] [--openapi-file FILE]` | Compile Diataxis Markdown (GFM tables, fenced code, rewritten `.html` links, optional `openapi.json`) to static HTML |
| `hooks` | `[install] [--repo DIR] [--check] [--json]` | Install or verify worktree-safe POSIX `pre-commit`, `commit-msg`, and `pre-push` hooks using `git rev-parse --git-path hooks` |
| `bootstrap` | `[--dir DIR] --ci-sha SHA40 [--service-name NAME] [--stack-name STACK] [--check] [--dry-run] [--force] [--json]` | Generate or verify `.github/dependabot.yml`, thin SHA-pinned workflow callers, idempotently merged `AGENTS.md` custom invariants, and ARM64 `Dockerfile` |
| `release next-version` | `[--repo-root DIR] [--tag-prefix P] [--path DIR] [--initial-version X.Y.Z] [--github-output FILE] [--json]` | Compute the next `<prefix>X.Y.Z` tag from conventional commits since the newest merged release tag (`!`/`BREAKING CHANGE:` major, `feat` minor, `fix`/`perf`/`revert` patch, else no release). Flags fall back to `[tool.platform_ci.release]`; `--github-output` appends `release`, `tag`, `bump`, `sha`, `consumers` and `consumer-names` step outputs (ADR-0016) |
| `bump-pins` | `--repo OWNER/NAME --sha SHA40 --tag TAG [--repo-root DIR] [--github-output FILE] [--json]` | Point every pin of one first-party repo at a release SHA across tracked workflows, actions, `package.json`, `pyproject.toml` and `Dockerfile*`, adding `# <tag>` on `uses:` and TOML lines. Only lines naming the repo change, so the diff passes `specops-guard --verify-pr`'s pin-bump exemption. Rejects owners outside `first_party_owners` when that is set. Outputs `changed_files`, `node_dirs` and `python_changed` for relocking (ADR-0016) |

---

## `spec-ops` Lifecycle Commands

Core PMaC commands used alongside `platform-ci` (run `uv run spec-ops --help` for full subcommand flags):

- `spec-ops health [--architecture] [--security]`: File length limits, numbering uniqueness, BC DAG, and worktree secret scan.
- `spec-ops schema check` & `spec-ops trace --verify`: Validate schema v2.0 frontmatter and 100% graph connectivity.
- `spec-ops worktree start <TASK_ID>` & `spec-ops worktree finish --task-id <TASK_ID>`: Provision isolated worktrees and squash-merge under `MERGE_LOCK`.
- `spec-ops test audit-anti-mock`: Verify zero private mock backdoors across `tests/`.
- `spec-ops docs build`: Compile SpecOps Diataxis documentation and 2D visualizer.

See [Workflows, Actions & Config Reference](workflows-and-config.md) for `pyproject.toml` configuration and GitHub Actions contracts.
