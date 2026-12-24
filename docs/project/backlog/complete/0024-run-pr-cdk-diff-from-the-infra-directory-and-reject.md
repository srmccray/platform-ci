---
id: '0024'
title: "Run the PR cdk diff from the infra directory and reject diffs that never ran"
status: Complete
prs:
  - "commit:b9b6193"
created: 2026-12-24
target_bc: aws_preflight
dependencies:
  - TASK-0012
governing_adrs:
  - ADR-0014
governing_prds:
  - PRD-0004
governing_stories:
  - US-0005
---

# TASK-0024: Run the PR cdk diff from the infra directory and reject diffs that never ran

## Summary
Consumer found it: movie-ranking-v2 TASK-0118 (PR #176). The `pr-aws-preflight` job in `reusable-deploy-serverless.yml` runs

```
npx --prefix "${{ inputs.infra-dir }}" cdk diff "${{ inputs.stack-name }}" --no-color > /tmp/cdk.diff 2>&1 || true
```

from the repository root. `--prefix` only selects where `npx` finds the binary, but cdk reads `cdk.json` from the working directory, so it prints `--app is required either in command-line, in cdk.json or in ~/.cdk.json` and exits non-zero. `|| true` hides that, and `aws-preflight --check-diff-file /tmp/cdk.diff --fail-on-replacement` then scans a file with no resources in it and passes.

The PR replacement gate has never checked anything since TASK-0012 (`496747a`) extracted the workflow. The consumers' original local workflows ran `cd infra && npx cdk diff`. The `deploy` job is unaffected because it sets `working-directory`.

1. **Workflow:** run `cdk diff` inside `inputs.infra-dir` and fail the step, printing the output, when cdk exits non-zero (without `--fail`, cdk diff exits 0 whether or not there are differences).
2. **CLI backstop:** `aws-preflight --check-diff-file` reports a `cdk-diff-missing` error when the file has no `Stack <name>` section, the header cdk prints for every diffed stack even when there are no differences. An empty or errored diff can then never pass the replacement gate.

## Acceptance Criteria
```gherkin
Scenario: A diff file without any stack section fails the replacement gate
  Given a cdk diff file containing only "--app is required either in command-line, in cdk.json or in ~/.cdk.json"
  When Ops runs platform-ci aws-preflight --check-diff-file <file> --fail-on-replacement
  Then the command exits 1 with a cdk-diff-missing finding
  And a diff with "Stack MyStack" followed by "There were no differences" exits 0

Scenario: The reusable preflight diffs from the infra directory and surfaces cdk errors
  Given reusable-deploy-serverless.yml
  When inspecting the pr-aws-preflight cdk diff step
  Then cdk diff runs inside inputs.infra-dir and a non-zero cdk exit fails the step
```

## Property Invariants
- For any diff text: if it has no line starting with `Stack `, `check_cdk_diff_present` returns one error finding; otherwise it returns none, whatever else the text contains.
- Prepending a `Stack X` header to any replacement-free diff never introduces a replacement finding.

## Mutation Testing Scope
- `src/platform_ci/aws_preflight/iam_and_diff.py` (`check_cdk_diff_present`)

## Definition of Done (Blackbox Frontdoor TDD)
1. CLI frontdoor tests and property tests pass (`uv run pytest`); ruff, mypy, invariants, supply-chain and specops-guard pass.
2. The release SHA is recorded; movie-ranking-v2 and identity-service bump to it in their own PRs and show a real `Stack …` diff in `pr-aws-preflight`.
