"""Shared reporting models for platform-ci checks."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Finding:
    """Single diagnostic finding emitted by a platform-ci check."""

    check: str
    message: str
    path: str = ""
    line: int | None = None
    severity: Literal["error", "warning"] = "error"

    def format_text(self) -> str:
        """Render the finding as a human-readable diagnostic line."""
        location = ""
        if self.path:
            location = f"{self.path}:{self.line}: " if self.line is not None else f"{self.path}: "
        prefix = "WARN" if self.severity == "warning" else "ERROR"
        return f"[{prefix}] ({self.check}) {location}{self.message}"

    def to_dict(self) -> dict[str, object]:
        """Serialize the finding to a JSON-compatible dictionary."""
        return {
            "check": self.check,
            "severity": self.severity,
            "path": self.path,
            "line": self.line,
            "message": self.message,
        }


@dataclass(frozen=True)
class CheckReport:
    """Aggregated outcome of running one or more platform-ci checks."""

    name: str
    findings: tuple[Finding, ...] = ()
    strict_warnings: bool = False

    @property
    def error_count(self) -> int:
        """Count findings with error severity."""
        return sum(1 for item in self.findings if item.severity == "error")

    @property
    def warning_count(self) -> int:
        """Count findings with warning severity."""
        return sum(1 for item in self.findings if item.severity == "warning")

    @property
    def passed(self) -> bool:
        """Return True when no errors exist and warnings are permitted or absent."""
        return self.error_count == 0 and (not self.strict_warnings or self.warning_count == 0)

    def format_text(self) -> str:
        """Render the full report as plain text."""
        status = "OK" if self.passed else "FAIL"
        header = (
            f"{status}: {self.name} "
            f"(errors={self.error_count}, warnings={self.warning_count})"
        )
        if not self.findings:
            return header
        lines = [header, *(finding.format_text() for finding in self.findings)]
        return "\n".join(lines)

    def to_dict(self) -> dict[str, object]:
        """Serialize the report to a JSON-compatible dictionary."""
        return {
            "name": self.name,
            "passed": self.passed,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "findings": [finding.to_dict() for finding in self.findings],
        }

    def to_json(self) -> str:
        """Serialize the report as pretty-printed JSON."""
        return json.dumps(self.to_dict(), indent=2)
