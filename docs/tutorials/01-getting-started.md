# Getting Started with platform-ci

This tutorial walks through installing `platform-ci`, verifying local SpecOps and supply-chain invariants, installing worktree-safe git hooks, and building the Diataxis documentation site.

## Prerequisites

- Python `3.13+`
- `uv` (`0.9.26+`)
- Git

## Step 1: Sync the Locked Environment

```bash
uv sync --locked
uv run platform-ci --version
```

## Step 2: Run Invariant, Supply-Chain, and SpecOps Gates

Run the same frontdoor checks locally that execute in GitHub Actions CI:

```bash
uv run platform-ci invariants --all
uv run platform-ci supply-chain
uv run platform-ci specops-guard --check-graph
uv run spec-ops health
```

## Step 3: Install Worktree-Safe Git Hooks

Inside any main checkout or SpecOps `.worktrees/<task-id>` sandbox:

```bash
uv run platform-ci hooks install
uv run platform-ci hooks install --check
```

## Step 4: Build Static Diataxis Documentation

```bash
uv run platform-ci build-docs --docs-dir docs --out site --base-url /platform-ci/ --site-title platform-ci
```

Next, see [Bootstrap a New Polyrepo Service](../how-to/bootstrap-project.md) or the full [CLI Reference](../reference/cli.md).
