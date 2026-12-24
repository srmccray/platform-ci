---
id: '0015'
title: Harden CLI AWS IAM ARNs specops-guard commit gate hooks and supply-chain sync for consumer cutover
status: Refined
created: 2026-12-23
target_bc: aws_preflight
dependencies:
  - TASK-0008
  - TASK-0009
  - TASK-0010
  - TASK-0013
governing_adrs:
  - ADR-0003
  - ADR-0005
  - ADR-0011
  - ADR-0013
  - ADR-0014
  - ADR-0015
governing_prds:
  - PRD-0002
  - PRD-0003
  - PRD-0004
  - PRD-0006
  - PRD-0007
governing_stories:
  - US-0002
  - US-0004
  - US-0005
  - US-0006
  - US-0008
  - US-0009
---

# TASK-0015: Harden CLI AWS IAM ARNs specops-guard commit gate hooks and supply-chain sync for consumer cutover

## Summary
Close every CLI parity gap uncovered during live `movie-ranking-v2` audit before downstream cutover:
1. **`aws_preflight` IAM ARNs & ECR policy actions**: Replace `ecr:DescribeRepositories`/`ecr:DescribeImages` with `ecr:GetRepositoryPolicy`/`ecr:SetRepositoryPolicy` and emit concrete IAM simulation ARNs (`stack/{prefix}/example`, `parameter/{ssm}/DATABASE_URL`, `function:{fn}`, `distribution/EEXAMPLE`, `s3:::{bucket}-example/index.html`, `role/cdk-hnb659fds-deploy-role-{account}-{region}`).
2. **`specops_guard` multi-trailer & staged `--verify-commit-msg` gate**: Require all cited `SpecOps-Task:` trailers in `evaluate_active_task_gate` to be `Refined`, and inspect staged files (`git diff --cached --name-only`) during `--verify-commit-msg` so `docs/`-only commits pass cleanly.
3. **`supply_chain` workflow `uses:` SHA sync**: In `find_git_sha_package_drift`, verify workflow/action `uses: .../<pkg>/...@<40-sha>` matches `[tool.uv.sources].<pkg>.rev`.
4. **`scaffold` `lambda-smoke`, `build-docs`, & `hooks`**: Add `--env`, `--default-test-env`, and `LAMBDA_TASK_ROOT` `sys.path` injection to `lambda_smoke.py` (synced to `actions/verify-lambda-container/lambda_smoke.py`); add title extraction and `Project Specs` sidebar section to `docs_builder.py`; include `ADR-0005` feature-branch backlog protection and staged `uv lock --check` in `hooks.py`.
5. **Consumer Parity Suite**: Add `tests/features/consumer_profiles.feature` & `tests/test_consumer_profiles.py` verifying the `movie-ranking-v2` `[tool.platform_ci]` profile end-to-end. Keep all files strictly under 400 lines per file (`ADR-0002`).

## Checkable Outcomes
1. `platform-ci aws-preflight` simulates concrete deploy-role ARNs matching `deploy-role.ts` without false denials.
2. `platform-ci specops-guard --verify-commit-msg` allows `docs/`-only staged commits and rejects any non-`Refined` trailer.
3. `platform-ci supply-chain`, `lambda-smoke --default-test-env`, `build-docs`, `hooks install`, and `test_consumer_profiles.py` pass on `movie-ranking-v2` consumer configuration.

## Acceptance Criteria

```gherkin
Scenario: Hardened platform-ci CLI passes full movie-ranking-v2 consumer profile parity checks
  Given a repository configured with the movie-ranking-v2 [tool.platform_ci] profile and concrete AWS deploy role ARNs
  When Dev runs invariants, supply-chain, specops-guard, aws-preflight, lambda-smoke, build-docs, and hooks install
  Then all checks exit 0 and detect any workflow SHA drift or non-Refined task trailer
```

## Hypothesis Invariant Properties
- `@given(...)`: Verify `default_action_resources` and `evaluate_active_task_gate` preserve concrete ARN formatting and reject mixed Refined/Proposed trailer lists across randomized inputs.

## Mutation Testing Scope
- `src/platform_ci/aws_preflight/iam_and_diff.py`, `src/platform_ci/specops_guard/graph_and_gate.py`, `src/platform_ci/supply_chain/node_and_policies.py`, `src/platform_ci/scaffold/hooks.py` (`>= 80%` `mutmut` kill score).

## Definition of Done
1. Blackbox CLI, BDD, and Hypothesis property tests pass (`uv run pytest`).
2. `mutmut` achieves `>= 80%` kill score on modified domain modules.
3. `uv run spec-ops health`, `uv run ruff check src tests`, `uv run mypy src`, and `uv lock --check` pass cleanly.
