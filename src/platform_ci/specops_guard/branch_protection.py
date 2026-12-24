"""Parameterized GitHub branch protection verifier and applier."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol


class GhRunner(Protocol):
    """Callable protocol wrapping `gh` CLI invocation."""

    def __call__(
        self, args: Sequence[str], *, input_text: str | None = None
    ) -> tuple[int, str, str]:
        """Run `gh` with arguments and optional stdin, returning (rc, stdout, stderr)."""


def _default_gh_runner(
    args: Sequence[str], *, input_text: str | None = None
) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["gh", *args],
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


@dataclass(frozen=True)
class BranchProtectionReport:
    """Outcome of inspecting GitHub branch protection compliance."""

    repo: str
    branch: str
    protected: bool
    enforce_admins: bool
    required_checks: tuple[str, ...]
    configured_checks: tuple[str, ...]
    missing_checks: tuple[str, ...]
    compliant: bool

    def to_dict(self) -> dict[str, object]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "repo": self.repo,
            "branch": self.branch,
            "protected": self.protected,
            "enforce_admins": self.enforce_admins,
            "required_checks": list(self.required_checks),
            "configured_checks": list(self.configured_checks),
            "missing_checks": list(self.missing_checks),
            "compliant": self.compliant,
        }

    def to_json(self) -> str:
        """Serialize report to pretty-printed JSON."""
        return json.dumps(self.to_dict(), indent=2)

    def format_text(self) -> str:
        """Render a human-readable summary."""
        status = "OK" if self.compliant else "FAIL"
        return (
            f"{status}: branch-protection {self.repo}@{self.branch} "
            f"(protected={self.protected}, enforce_admins={self.enforce_admins}, "
            f"missing={list(self.missing_checks)})"
        )


def build_protection_payload(
    required_checks: Sequence[str],
    *,
    enforce_admins: bool = True,
) -> dict[str, object]:
    """Build GitHub REST API branch-protection PUT payload."""
    return {
        "required_status_checks": {
            "strict": True,
            "contexts": [check for check in required_checks if check.strip()],
        },
        "enforce_admins": enforce_admins,
        "required_pull_request_reviews": None,
        "restrictions": None,
    }


def evaluate_branch_protection(
    payload: Mapping[str, object] | None,
    *,
    repo: str,
    branch: str,
    required_checks: Sequence[str],
) -> BranchProtectionReport:
    """Evaluate a GitHub branch-protection API response payload."""
    expected = tuple(check.strip() for check in required_checks if check.strip())
    if payload is None:
        return BranchProtectionReport(
            repo=repo,
            branch=branch,
            protected=False,
            enforce_admins=False,
            required_checks=expected,
            configured_checks=(),
            missing_checks=expected,
            compliant=False,
        )

    rsc = payload.get("required_status_checks")
    configured: list[str] = []
    if isinstance(rsc, Mapping):
        contexts = rsc.get("contexts")
        if isinstance(contexts, list):
            configured.extend(str(item) for item in contexts if str(item).strip())
        checks = rsc.get("checks")
        if isinstance(checks, list):
            for entry in checks:
                if isinstance(entry, Mapping) and entry.get("context"):
                    ctx = str(entry["context"]).strip()
                    if ctx and ctx not in configured:
                        configured.append(ctx)

    ea_raw = payload.get("enforce_admins")
    if isinstance(ea_raw, Mapping):
        enforce_admins = bool(ea_raw.get("enabled", False))
    else:
        enforce_admins = bool(ea_raw)

    configured_set = set(configured)
    missing = tuple(check for check in expected if check not in configured_set)
    compliant = enforce_admins and len(missing) == 0
    return BranchProtectionReport(
        repo=repo,
        branch=branch,
        protected=True,
        enforce_admins=enforce_admins,
        required_checks=expected,
        configured_checks=tuple(configured),
        missing_checks=missing,
        compliant=compliant,
    )


def inspect_or_apply_branch_protection(
    *,
    repo: str,
    branch: str,
    required_checks: Sequence[str],
    apply: bool = False,
    runner: GhRunner | None = None,
) -> BranchProtectionReport:
    """Inspect (and optionally apply) GitHub branch protection rules via `gh api`."""
    gh = runner or _default_gh_runner
    endpoint = f"repos/{repo}/branches/{branch}/protection"
    if apply:
        payload_json = json.dumps(build_protection_payload(required_checks))
        rc_put, _, err_put = gh(
            ["api", "--method", "PUT", endpoint, "--input", "-"],
            input_text=payload_json,
        )
        if rc_put != 0:
            raise RuntimeError(f"Failed to apply branch protection: {err_put.strip()}")

    rc_get, out_get, err_get = gh(["api", endpoint], input_text=None)
    if rc_get != 0:
        lowered = (out_get + err_get).lower()
        if "404" in lowered or "not protected" in lowered:
            return evaluate_branch_protection(
                None, repo=repo, branch=branch, required_checks=required_checks
            )
        raise RuntimeError(f"Failed to query branch protection: {err_get.strip()}")

    parsed = json.loads(out_get) if out_get.strip() else {}
    return evaluate_branch_protection(
        parsed if isinstance(parsed, Mapping) else None,
        repo=repo,
        branch=branch,
        required_checks=required_checks,
    )
