"""Mutmut results parser and >= 80% mutation kill score gate."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

_PER_LINE_RE = re.compile(r":\s*(killed|timeout|survived|suspicious)\s*$", re.IGNORECASE)
_SUMMARY_RE = re.compile(
    r"^\s*(killed|timeout|survived|suspicious)\s*:\s*(\d+)\s*$", re.IGNORECASE
)


@dataclass(frozen=True)
class MutationReport:
    """Structured outcome of evaluating a mutmut results summary."""

    killed: int
    timeout: int
    survived: int
    suspicious: int
    min_score: float
    require_mutants: bool
    score: float
    passed: bool

    @property
    def total_scored(self) -> int:
        """Total scored mutants across killed, timeout, survived, and suspicious."""
        return self.killed + self.timeout + self.survived + self.suspicious

    @property
    def effective_killed(self) -> int:
        """Mutants neutralized by test failure or timeout."""
        return self.killed + self.timeout

    def to_dict(self) -> dict[str, object]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "killed": self.killed,
            "timeout": self.timeout,
            "survived": self.survived,
            "suspicious": self.suspicious,
            "total_scored": self.total_scored,
            "effective_killed": self.effective_killed,
            "min_score": self.min_score,
            "require_mutants": self.require_mutants,
            "score": round(self.score, 2),
            "passed": self.passed,
        }

    def to_json(self) -> str:
        """Serialize report to pretty-printed JSON."""
        return json.dumps(self.to_dict(), indent=2)

    def format_text(self) -> str:
        """Format report as a single diagnostic summary line."""
        status = "OK" if self.passed else "FAIL"
        return (
            f"{status}: mutation-gate score={self.score:.1f}% "
            f"({self.effective_killed}/{self.total_scored} effective killed, "
            f"min={self.min_score:.1f}%)"
        )


def compute_mutation_score(
    *,
    killed: int,
    timeout: int,
    survived: int,
    suspicious: int = 0,
) -> float:
    """Compute mutation kill percentage counting timeout as killed."""
    total = killed + timeout + survived + suspicious
    if total <= 0:
        return 100.0
    return ((killed + timeout) / total) * 100.0


def evaluate_mutation_gate(
    *,
    killed: int,
    timeout: int,
    survived: int,
    suspicious: int = 0,
    min_score: float = 80.0,
    require_mutants: bool = False,
) -> MutationReport:
    """Evaluate counts against min_score and optional require_mutants threshold."""
    score = compute_mutation_score(
        killed=killed, timeout=timeout, survived=survived, suspicious=suspicious
    )
    total = killed + timeout + survived + suspicious
    has_mutants = total > 0 or not require_mutants
    passed = has_mutants and score >= min_score
    return MutationReport(
        killed=killed,
        timeout=timeout,
        survived=survived,
        suspicious=suspicious,
        min_score=min_score,
        require_mutants=require_mutants,
        score=score,
        passed=passed,
    )


def parse_mutmut_results_text(text: str) -> dict[str, int]:
    """Parse mutmut results output from per-mutant lines or summary count lines."""
    per_line = {"killed": 0, "timeout": 0, "survived": 0, "suspicious": 0}
    summary = {"killed": 0, "timeout": 0, "survived": 0, "suspicious": 0}
    saw_per_line = False
    saw_summary = False

    for line in text.splitlines():
        if summary_match := _SUMMARY_RE.match(line):
            key = summary_match.group(1).lower()
            summary[key] += int(summary_match.group(2))
            saw_summary = True
            continue
        if per_match := _PER_LINE_RE.search(line):
            key = per_match.group(1).lower()
            per_line[key] += 1
            saw_per_line = True

    if saw_per_line:
        return per_line
    if saw_summary:
        return summary
    return per_line
