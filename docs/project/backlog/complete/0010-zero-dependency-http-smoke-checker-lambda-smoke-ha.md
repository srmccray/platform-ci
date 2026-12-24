---
id: '0010'
title: Zero-dependency HTTP smoke checker Lambda smoke harness and static docs builder
status: Complete
prs:
  - "#10"
governing_adrs:
- ADR-0002
- ADR-0003
- ADR-0004
- ADR-0006
- ADR-0009
- ADR-0013
governing_prds:
- PRD-0007
governing_stories:
- US-0006
target_bc: scaffold
---

# TASK-0010: Zero-dependency HTTP smoke checker Lambda smoke harness and static docs builder

## Summary
Extract `smoke_check.py`, `lambda_smoke.py`, and `build_docs.py` into pure-stdlib `src/platform_ci/scaffold/` modules (`smoke.py`, `lambda_smoke.py`, `docs_builder.py`, plus `cli.py:register_cli`) exposing `uv run platform-ci smoke-check`, `uv run platform-ci lambda-smoke`, and `uv run platform-ci build-docs`. Keep every module strictly under 400 lines per file (ADR-0002).

## Checkable Outcomes
1. `platform-ci smoke-check` uses stdlib `urllib.request` with retries, checking `/healthz` (`?check_db=true` accepting `db == "ok"` or `db_checked is True`), root HTML shell, and optional `--check-oidc` (`/.well-known/jwks.json`, `/.well-known/openid-configuration`).
2. `platform-ci lambda-smoke` validates `--zip` / `--max-zip-mb` budgets and offline API Gateway v2 `/healthz` (plus optional `--check-oidc`) handler invocation.
3. `platform-ci build-docs` compiles `docs/` Markdown (GFM tables, fenced code, rewritten `.html` links, Diataxis nav, optional `openapi.json`) into static HTML.

## Acceptance Criteria

```gherkin
Scenario: Smoke checker, Lambda smoke verifier, and static docs builder run with pure stdlib
  Given a local HTTP test server, an API Gateway v2 handler module, and a docs/ Markdown tree
  When Ops runs `platform-ci smoke-check`, `platform-ci lambda-smoke`, and `platform-ci build-docs`
  Then all three commands exit 0 with structured outputs and compiled HTML pages
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `normalize_base_url`, `_rewrite_link`, and `validate_healthz` preserve URL/link invariants and JSON contract validation across randomized inputs.

## Mutation Testing Scope
- `src/platform_ci/scaffold/smoke.py`, `src/platform_ci/scaffold/docs_builder.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on `src/platform_ci/scaffold/`.
3. `uv run spec-ops health`, `uv run ruff check src tests`, and `uv run mypy src` pass cleanly.
