"""Periodic read-only dependency audit and release-age cooldown helper (ADR-0014)."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

from platform_ci.core import PlatformCiConfig, SupplyChainConfig
from platform_ci.supply_chain.node_and_policies import run_supply_chain_checks

MIN_COOLDOWN_DAYS = 7


class AuditCmdRunner(Protocol):
    """Protocol for running read-only audit commands in a target directory."""

    def __call__(self, cmd: list[str], *, cwd: Path) -> tuple[bool, str]:
        """Execute `cmd` in `cwd` and return `(ok, combined_output)`."""
        ...


def compute_cooldown_cutoff(
    reference: datetime | None = None,
    *,
    cooldown_days: int = MIN_COOLDOWN_DAYS,
    allow_emergency_cve: bool = False,
) -> datetime:
    """Return UTC release-age cutoff enforcing >= 7 day cooldown unless emergency override."""
    if cooldown_days < 0:
        raise ValueError(f"cooldown_days must be non-negative (got {cooldown_days})")
    if not allow_emergency_cve and cooldown_days < MIN_COOLDOWN_DAYS:
        raise ValueError(
            f"cooldown_days must be >= {MIN_COOLDOWN_DAYS} unless allow_emergency_cve=True "
            f"(got {cooldown_days})"
        )
    now_utc = (
        reference if reference is not None else datetime.now(UTC)
    ).astimezone(UTC)
    return now_utc - timedelta(days=cooldown_days)


def format_refresh_commands(
    cutoff: datetime,
    *,
    node_dirs: Sequence[str] = ("infra",),
) -> dict[str, object]:
    """Generate copy-pasteable manual dependency review and refresh commands."""
    cutoff_iso = cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")
    node_audits = [
        (
            "npm ci --ignore-scripts && npm audit --audit-level=high"
            if d in (".", "")
            else f"(cd {d} && npm ci --ignore-scripts && npm audit --audit-level=high)"
        )
        for d in node_dirs
    ]
    return {
        "python_lock_refresh": f"uv lock --upgrade --exclude-newer {cutoff_iso}",
        "python_audit": (
            "uv export --frozen --no-editable --no-emit-workspace --no-hashes "
            "-o /tmp/audit-reqs.txt "
            "&& uv run pip-audit -r /tmp/audit-reqs.txt --no-deps --disable-pip "
            "&& rm -f /tmp/audit-reqs.txt"
        ),
        "node_audits": node_audits,
        "supply_chain_check": "uv run platform-ci supply-chain",
    }


def _default_cmd_runner(cmd: list[str], *, cwd: Path) -> tuple[bool, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, output


def build_audit_report(
    *,
    repo_root: Path,
    config: SupplyChainConfig | None = None,
    cooldown_days: int = MIN_COOLDOWN_DAYS,
    allow_emergency_cve: bool = False,
    run_audits: bool = False,
    reference: datetime | None = None,
    cmd_runner: AuditCmdRunner | None = None,
) -> dict[str, object]:
    """Build dependency-review report with UTC cutoff_iso and optional read-only audit runs."""
    cfg = config or PlatformCiConfig.from_pyproject(repo_root).supply_chain
    cutoff = compute_cooldown_cutoff(
        reference,
        cooldown_days=cooldown_days,
        allow_emergency_cve=allow_emergency_cve,
    )
    cutoff_iso = cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")
    now_utc = (reference or datetime.now(UTC)).astimezone(UTC)
    report: dict[str, object] = {
        "generated_at": now_utc.isoformat(),
        "cooldown_days": cooldown_days,
        "cutoff_iso": cutoff_iso,
        "cooldown_cutoff": cutoff_iso,
        "emergency_cve_override": allow_emergency_cve,
        "manual_refresh_commands": format_refresh_commands(cutoff, node_dirs=cfg.node_dirs),
        "audits": {},
        "passed": True,
    }
    if run_audits:
        runner = cmd_runner or _default_cmd_runner
        sc_report = run_supply_chain_checks(repo_root, cfg)
        audits: dict[str, dict[str, object]] = {
            "supply_chain": {"ok": sc_report.passed, "detail": sc_report.format_text()},
        }
        all_ok = sc_report.passed
        for raw_dir in cfg.node_dirs:
            pkg_dir = repo_root if raw_dir in (".", "") else repo_root / raw_dir
            if not (pkg_dir / "package.json").is_file():
                continue
            label = "npm_audit_root" if raw_dir in (".", "") else f"npm_audit_{raw_dir}"
            ok, detail = runner(["npm", "audit", "--audit-level=high"], cwd=pkg_dir)
            audits[label] = {"ok": ok, "detail": detail}
            all_ok = all_ok and ok
        report["audits"] = audits
        report["passed"] = all_ok
    return report
