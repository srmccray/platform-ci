"""Frontdoor BDD and Hypothesis property tests for dependency-audit and cooldown cutoff."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.core import SupplyChainConfig
from platform_ci.supply_chain import (
    MIN_COOLDOWN_DAYS,
    build_audit_report,
    compute_cooldown_cutoff,
    format_refresh_commands,
)

scenarios("features/dependency_audit.feature")


class StubCmdRunner:
    def __init__(self, ok: bool) -> None:
        self.ok = ok
        self.calls: list[tuple[list[str], Path]] = []

    def __call__(self, cmd: list[str], *, cwd: Path) -> tuple[bool, str]:
        self.calls.append((cmd, cwd))
        return self.ok, ("0 vulnerabilities" if self.ok else "high vulnerability found")


@bdd_given("a repository with uv.lock and configured node_dirs", target_fixture="audit_repo")
def given_audit_repo(tmp_path: Path) -> Path:
    (tmp_path / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    (tmp_path / "infra").mkdir()
    (tmp_path / "infra" / "package.json").write_text('{"dependencies": {"a": "1.0.0"}}\n', encoding="utf-8")
    (tmp_path / "infra" / "package-lock.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "infra" / ".npmrc").write_text(
        "ignore-scripts=true\nsave-exact=true\npackage-lock=true\n", encoding="utf-8"
    )
    return tmp_path


@when("Robin runs `uv run platform-ci dependency-audit --cooldown-days 7 --json`", target_fixture="audit_cli_run")
def when_run_audit_cli(audit_repo: Path, capsys: CaptureFixture[str]) -> tuple[int, str, Path]:
    code = main(["dependency-audit", "--repo-root", str(audit_repo), "--cooldown-days", "7", "--json"])
    out = capsys.readouterr().out
    return code, out, audit_repo


@then("the CLI exits 0 with UTC cutoff_iso and exits 1 if --cooldown-days 3 is passed without --allow-emergency-cve")
def then_audit_cli_valid(
    audit_cli_run: tuple[int, str, Path], capsys: CaptureFixture[str]
) -> None:
    code, out, repo = audit_cli_run
    assert code == 0
    data = json.loads(out)
    assert data["passed"] is True
    assert data["cooldown_days"] == 7
    assert data["cutoff_iso"].endswith("Z")
    assert "uv lock --upgrade --exclude-newer" in data["manual_refresh_commands"]["python_lock_refresh"]

    assert main(["dependency-audit", "--repo-root", str(repo), "--cooldown-days", "3"]) == 1
    assert "ERROR:" in capsys.readouterr().err
    assert (
        main(
            [
                "dependency-audit",
                "--repo-root",
                str(repo),
                "--cooldown-days",
                "3",
                "--allow-emergency-cve",
            ]
        )
        == 0
    )
    assert "Dependency Audit Report" in capsys.readouterr().out


def test_build_audit_report_with_run_audits_and_node_dirs(tmp_path: Path) -> None:
    """build_audit_report executes read-only supply-chain and npm audits per node_dir."""
    (tmp_path / "infra").mkdir()
    (tmp_path / "infra" / "package.json").write_text('{"dependencies": {"a": "1.0.0"}}\n', encoding="utf-8")
    (tmp_path / "infra" / "package-lock.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "infra" / ".npmrc").write_text(
        "ignore-scripts=true\nsave-exact=true\npackage-lock=true\n", encoding="utf-8"
    )
    ref = datetime(2026, 12, 23, 12, 30, 0, tzinfo=UTC)
    ok_runner = StubCmdRunner(ok=True)
    rep_ok = build_audit_report(
        repo_root=tmp_path,
        config=SupplyChainConfig(node_dirs=("infra", "web")),
        run_audits=True,
        reference=ref,
        cmd_runner=ok_runner,
    )
    assert rep_ok["passed"] is True
    assert rep_ok["generated_at"] == "2026-12-23T12:30:00+00:00"
    assert rep_ok["cutoff_iso"] == "2026-12-16T12:30:00Z"
    assert rep_ok["cooldown_cutoff"] == "2026-12-16T12:30:00Z"
    assert rep_ok["emergency_cve_override"] is False
    assert rep_ok["audits"] == {
        "supply_chain": {"ok": True, "detail": "OK: supply-chain (errors=0, warnings=0)"},
        "npm_audit_infra": {"ok": True, "detail": "0 vulnerabilities"},
    }
    assert ok_runner.calls == [(["npm", "audit", "--audit-level=high"], tmp_path / "infra")]

    fail_runner = StubCmdRunner(ok=False)
    rep_fail = build_audit_report(
        repo_root=tmp_path,
        config=SupplyChainConfig(node_dirs=("infra",)),
        run_audits=True,
        reference=ref,
        cmd_runner=fail_runner,
    )
    assert rep_fail["passed"] is False

    cmds = format_refresh_commands(ref, node_dirs=(".", "web"))
    assert cmds == {
        "python_lock_refresh": "uv lock --upgrade --exclude-newer 2026-12-23T12:30:00Z",
        "python_audit": (
            "uv export --frozen --no-editable --no-emit-workspace --no-hashes "
            "-o /tmp/audit-reqs.txt "
            "&& uv run pip-audit -r /tmp/audit-reqs.txt --no-deps --disable-pip "
            "&& rm -f /tmp/audit-reqs.txt"
        ),
        "node_audits": [
            "npm ci --ignore-scripts && npm audit --audit-level=high",
            "(cd web && npm ci --ignore-scripts && npm audit --audit-level=high)",
        ],
        "supply_chain_check": "uv run platform-ci supply-chain",
    }

    # Exercise root '.' node_dir and default cmd_runner cleanly
    (tmp_path / "package.json").write_text('{"dependencies": {"a": "1.0.0"}}\n', encoding="utf-8")
    rep_root = build_audit_report(
        repo_root=tmp_path,
        config=SupplyChainConfig(node_dirs=(".",)),
        run_audits=True,
        reference=ref,
    )
    assert "npm_audit_root" in str(rep_root["audits"])
    assert rep_root["passed"] is False
    with pytest.raises(ValueError, match="non-negative"):
        compute_cooldown_cutoff(ref, cooldown_days=-1, allow_emergency_cve=True)


@settings(max_examples=25)
@given(days=st.integers(min_value=0, max_value=60), allow=st.booleans())
def test_compute_cooldown_cutoff_property(days: int, allow: bool) -> None:
    """Cooldown <7 days fails unless allow_emergency_cve=True; valid calls return UTC delta."""
    ref = datetime(2026, 12, 23, 10, 0, 0, tzinfo=UTC)
    if days < MIN_COOLDOWN_DAYS and not allow:
        with pytest.raises(ValueError):
            compute_cooldown_cutoff(ref, cooldown_days=days, allow_emergency_cve=allow)
    else:
        cutoff = compute_cooldown_cutoff(ref, cooldown_days=days, allow_emergency_cve=allow)
        assert cutoff.tzinfo == UTC
        assert cutoff == ref - timedelta(days=days)
