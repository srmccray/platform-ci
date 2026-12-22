# ADR-0009: Property-Based Testing (Hypothesis) and Mutation Testing Gates

## Status
Accepted

## Date
2026-12-21

## Context
`platform-ci` implements regex/AST parsers, YAML frontmatter readers, supply-chain scanners, and mutation-score evaluators. Example-based unit tests alone miss edge cases in malformed inputs and weak assertions.

## Decision
1. All parsers, invariant scanners, and threshold evaluators maintain Hypothesis `@given(...)` property tests in `tests/`.
2. Core domain modules maintain a minimum `80%` mutant kill score under `mutmut`.

## Consequences
- **Positive**: High confidence that invariant scanners neither false-negative on malformed pins nor crash on adversarial inputs.
- **Negative**: Requires maintaining fast, deterministic property test suites alongside unit and BDD tests.
