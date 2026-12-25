---
id: '0033'
title: Smoke check accepts a sign-in redirect for gated SPAs
status: Complete
prs: ["#2"]
dependencies: []
governing_adrs:
- ADR-0016
governing_prds:
- PRD-0007
governing_stories:
- US-0006
target_bc: scaffold
---

# TASK-0033: Smoke check accepts a sign-in redirect for gated SPAs

## Summary
local-weather is moving its whole site behind sign-in (its PRD-0010). Once it does, `/` answers a `302` to a sign-in route instead of the SPA shell. Today's `spa_html` check breaks in one of two ways:
- **It passes for the wrong reason.** `urllib` follows redirects, and the redirect chain ends on the identity provider's `200` HTML page.
- **It fails every deploy.** The deploy workflow then rolls back the live alias.

`--no-spa` exists on the CLI but not as a workflow input, and dropping the check loses the CloudFront-to-S3 signal.

Add `platform-ci smoke-check --spa-expect-redirect <path-prefix>`:
- The `spa_html` check fetches `/` **without following redirects**.
- It passes only on `301`/`302`/`303`/`307`/`308` whose `Location` path starts with the prefix. The `Location` may be absolute or relative.
- Anything else fails with `expected redirect to <prefix>, got <status>` (or `... got <location>`).

Expose the flag as an optional `smoke-spa-expect-redirect` string input (default `""`) on `reusable-deploy-serverless.yml` and `reusable-canary.yml`.

The change is additive: with the flag and the input unset, behaviour is unchanged for every existing consumer. The release is therefore minor, and the downstream pin PRs auto-merge.

## Acceptance Criteria
```gherkin
Scenario: Gated root passes when it redirects to the sign-in route
  Given a server whose `/` answers `302` to `/api/v1/auth/resume?return_to=%2F`
  When `platform-ci smoke-check --base-url <url> --spa-expect-redirect /api/v1/auth/resume` runs
  Then the `spa_html` check passes without requesting the redirect target

Scenario: Gated root fails when it serves the SPA anonymously
  Given a server whose `/` answers `200` HTML
  When the same command runs
  Then the check fails with `expected redirect to /api/v1/auth/resume, got 200`
```

## Property Invariants
- Only a redirect status whose `Location` path starts with the prefix passes. Every other status, or any other location, fails (Hypothesis over status codes and locations).

## Mutation Testing Scope
- `src/platform_ci/scaffold/smoke.py`: the new validator and the no-redirect fetch stay >=80% killed.

## Definition of Done
1. A BDD scenario drives the CLI against a local HTTP server for both outcomes, and confirms the redirect target is never requested.
2. A workflow contract test confirms that both reusable workflows declare the input with default `""`, pass it through `env` (no `${{ }}` inside `run:`), and add the flag only when it is non-empty.
3. `docs/reference/cli.md` and the workflow reference document the flag and the input.
4. `uv run pytest`, `uv run platform-ci invariants --all` and `uv run spec-ops health` pass.

## Completion Evidence (2026-12-25)

Released in **v0.3.0** (`7617f733ba93d5972da52cc24438c7835ac32d47`). It reached the consumers as auto-merged pin bumps, including local-weather #25. With the flag and input unset, behaviour is unchanged. `smoke.py` joined the mutation scope at 81% (211/261 killed).
