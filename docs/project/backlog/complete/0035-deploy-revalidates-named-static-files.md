---
id: '0035'
title: Deploy revalidates named static files on every load
status: Complete
prs: ["#10", "#11"]
dependencies: []
governing_adrs:
- ADR-0016
governing_prds:
- PRD-0007
governing_stories:
- US-0006
target_bc: scaffold
---

# TASK-0035: Deploy revalidates named static files on every load

## Summary
Add a `static-revalidate-paths` input to `reusable-deploy-serverless.yml`. It is a space-separated list of paths relative to the synced directory, and AWS CLI filter globs are allowed, such as `sw.js manifest.webmanifest icons/*`.

- **Upload.** Those files are excluded from the immutable `aws s3 sync` and then uploaded with `Cache-Control: no-cache`, the way `index.html` already gets its own upload.
- **Default.** When the input is empty, the commands run are identical to v0.5.0.
- **Globs.** Paths are split without shell globbing, so `icons/*` reaches the AWS CLI as a filter and is never expanded by the runner's shell.

## Problem Statement & Context
The deploy syncs every static file except `index.html` as `public,max-age=31536000,immutable`. That is right for content-hashed `/assets/*`. But files that keep their names, such as a web manifest, icons or a service worker, can then stay stale in a browser for a year.

local-weather needs this (its TASK-0054 and TASK-0055).

## Acceptance Criteria
```gherkin
Scenario: Named files revalidate
  Given static-revalidate-paths "sw.js manifest.webmanifest icons/*"
  When the sync step's script runs against a stub aws CLI
  Then the sync excludes each path, each path is uploaded with --cache-control "no-cache", and the sync still carries the immutable cache control

Scenario: Default unchanged
  Given no static-revalidate-paths
  When the sync step's script runs against a stub aws CLI
  Then exactly the v0.5.0 sync and index.html commands run
```

## Property Invariants (Hypothesis)
- For any list of 0 to 4 safe relative paths, every path appears once as a sync `--exclude` and once as a no-cache `--include`, and no other no-cache upload runs.

## Definition of Done
1. Tests execute the step's actual `run:` script, extracted from the workflow text, with a stub `aws` on `PATH`. No live AWS.
2. The workflow stays under its line budget, and the input is documented in `docs/reference/workflows-and-config.md`.
3. `uv run pytest` and `uv run spec-ops health` pass.

## Completion Evidence (2026-12-27)

Released in **v0.6.0** (`9cfeb0efaf3af5789a66cc17976f6e37a2e2a0eb`).

- `tests/test_static_revalidate.py` runs the step's actual script against a stub aws CLI. The default commands are identical to v0.5.0; each path is excluded from the sync and uploaded no-cache; globs are never shell-expanded (a property test).
- Consumed by local-weather TASK-0055 through the auto-merged pin PR (local-weather #70).
