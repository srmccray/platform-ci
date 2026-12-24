# Contributing to `platform-ci`

`platform-ci` uses the **Diataxis documentation framework** (`tutorials/`, `how-to/`, `reference/`, `explanation/`) and **upstream-first polyrepo release discipline** (`ADR-0015`).

---

## Upstream-First Change Workflow (`ADR-0015`)

1. **Maintain Backward Compatibility**: Consumer repositories pin `srmccray/platform-ci` by exact 40-char commit SHA. Never remove or break existing CLI flags, composite action inputs, or `workflow_call` inputs without an explicit versioned migration.
2. **Keep Runtime Dependencies Empty (`ADR-0013`)**: Keep `[project].dependencies = []` pure Python 3.13 stdlib; optional cloud SDKs (`boto3`) belong only in `[project.optional-dependencies] aws`.
3. **Keep Docs & Contracts Synchronized**:
   - Updating a CLI subcommand/flag requires updating [CLI Reference](reference/cli.md).
   - Adding or changing `[tool.platform_ci.*]` fields, composite action inputs, or `reusable-*.yml` inputs requires updating [Workflows, Actions & Config Reference](reference/workflows-and-config.md).
   - Keep every source, test, and documentation file strictly under `400` lines (`<500` hard limit, `ADR-0002`).

## Local Preflight Verification

Run the full preflight suite before pushing to `main` or opening a PR:

```bash
uv lock --check
uv run ruff check src tests
uv run mypy src
uv run pytest
uv run mutmut run
uv run platform-ci invariants --all
uv run platform-ci supply-chain
uv run platform-ci specops-guard --check-graph
uv run spec-ops health --architecture --security
uv run spec-ops schema check
uv run spec-ops trace --verify
uv run spec-ops docs build
```
