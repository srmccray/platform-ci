---
id: '0017'
title: Execute movie-ranking-v2 Milestone 17 SpecOps cutover onto SHA-pinned platform-ci
status: Complete
prs: ["srmccray/movie-ranking-v2#162", "srmccray/movie-ranking-v2#163", "srmccray/movie-ranking-v2#164", "srmccray/movie-ranking-v2#165"]
dependencies:
- TASK-0014
- TASK-0015
- TASK-0016
governing_adrs:
- ADR-0003
- ADR-0005
- ADR-0011
- ADR-0013
- ADR-0014
- ADR-0015
governing_prds:
- PRD-0005
- PRD-0006
- PRD-0007
governing_stories:
- US-0007
- US-0008
- US-0009
target_bc: scaffold
---

# TASK-0017: Execute movie-ranking-v2 Milestone 17 SpecOps cutover onto SHA-pinned platform-ci

## Summary
Execute the live consumer migration of `srmccray/movie-ranking-v2` onto the published 40-char SHA of `srmccray/platform-ci` (`ADR-0015`):
1. Author Milestone 17 SpecOps artifacts (`ADR-0027`, BDD user stories, `TASK-0109`, `TASK-0110`, `PRD-0007`/`PRD-0008`/`PRIORITY.md`/`ROADMAP.md`) in `movie-ranking-v2` via PR.
2. Execute `TASK-0109` PR: pin `platform-ci` in `[dependency-groups] dev`, configure `[tool.platform_ci.*]`, switch `ci.yml` to `platform-ci/actions/*` + CLI gates (preserving `SpecOps Invariant & Health Check`), install worktree-safe hooks, retire duplicated guardrail scripts, and migrate tests to public frontdoors.
3. Execute `TASK-0110` PR: replace `deploy.yml`, `canary.yml`, `deploy-pages.yml`, `mutation.yml` with thin `reusable-*.yml` callers, add `dependency-audit.yml`, delete `.github/actions/setup-python-uv` + remaining extracted scripts, verify live `Deploy Movie Ranking v2` + `https://movies.stephenmccray.com` `/healthz?check_db=true` smoke check, and close Milestone 17 via PR.
4. Record verified cutover notes in `platform-ci` Diataxis migration docs (`docs/how-to/migrate-existing-polyrepo-service.md` and `docs/explanation/polyrepo-audit-and-extraction-blueprint.md`).

## Checkable Outcomes
1. `movie-ranking-v2` merges Milestone 17 PRs cleanly with `SpecOps Invariant & Health Check`, `Deploy Movie Ranking v2`, and `uv export --no-dev` zero-bloat checks passing.
2. `https://movies.stephenmccray.com` passes `uv run platform-ci smoke-check --check-db` post-deploy.
3. `platform-ci` Diataxis migration docs reflect any real-world cutover adjustments.

## Acceptance Criteria

```gherkin
Scenario: Live movie-ranking-v2 cutover deploys cleanly onto SHA-pinned platform-ci
  Given published srmccray/platform-ci SHA and Milestone 17 SpecOps tasks in movie-ranking-v2
  When Dev merges TASK-0109 and TASK-0110 PRs in movie-ranking-v2 and updates platform-ci migration notes
  Then all GitHub Actions CI/CD workflows, live movies.stephenmccray.com smoke checks, and platform-ci doc gates pass
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `docs/` link-checking and Diataxis section helpers remain valid after cutover documentation updates.

## Mutation Testing Scope
- `tests/test_diataxis_docs.py`, `tests/test_consumer_profiles.py`.

## Definition of Done
1. All Milestone 17 PRs merged in `movie-ranking-v2` and live `movies.stephenmccray.com` smoke check passes.
2. `platform-ci` migration docs updated and verified (`pytest`, `health`, `invariants --all`, `docs build`, pushed to `origin/main`).
