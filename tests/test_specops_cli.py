"""Blackbox, BDD, and Hypothesis tests for mutation_gate, branch_protection, and specops_guard CLI."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture, MonkeyPatch
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main
from platform_ci.specops_guard import (
    build_protection_payload,
    compute_mutation_score,
    evaluate_branch_protection,
    evaluate_mutation_gate,
    inspect_or_apply_branch_protection,
    parse_mutmut_results_text,
)


@scenario(
    "features/specops_cli.feature",
    "Mutation gate and branch protection CLI enforce thresholds",
)
def test_mutation_and_branch_protection_bdd() -> None:
    """Execute BDD scenario for mutation gate and branch protection."""


@bdd_given("a mutmut results file and a branch protection API payload", target_fixture="ctx")
def given_results_and_payload(tmp_path: Path) -> dict[str, object]:
    results_file = tmp_path / "mutmut.txt"
    results_file.write_text(
        "mod.a: killed\nmod.b: killed\nmod.c: killed\nmod.d: timeout\nmod.e: survived\n",
        encoding="utf-8",
    )
    low_file = tmp_path / "mutmut_low.txt"
    low_file.write_text("mod.a: killed\nmod.b: survived\n", encoding="utf-8")
    payload: dict[str, object] = {
        "required_status_checks": {"contexts": ["SpecOps Gate", "Unit Tests"]},
        "enforce_admins": {"enabled": True},
    }
    return {"results_file": results_file, "low_file": low_file, "payload": payload}


@when(
    "Robin runs `uv run platform-ci mutation-gate --min-score 80 --require-mutants` "
    "and `uv run platform-ci branch-protection --check`"
)
def when_run_gates(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    results_file = ctx["results_file"]
    low_file = ctx["low_file"]
    payload = ctx["payload"]
    assert isinstance(results_file, Path) and isinstance(low_file, Path) and isinstance(payload, dict)

    ctx["mut_ok"] = main(
        ["mutation-gate", "--results-file", str(results_file), "--min-score", "80", "--require-mutants", "--json"]
    )
    ctx["mut_ok_out"] = json.loads(capsys.readouterr().out)
    ctx["mut_fail"] = main(
        ["mutation-gate", "--results-file", str(low_file), "--min-score", "80", "--require-mutants"]
    )
    capsys.readouterr()

    ctx["bp_ok"] = evaluate_branch_protection(
        payload,
        repo="srmccray/platform-ci",
        branch="main",
        required_checks=["SpecOps Gate"],
    )
    ctx["bp_fail"] = evaluate_branch_protection(
        payload,
        repo="srmccray/platform-ci",
        branch="main",
        required_checks=["SpecOps Gate", "Missing Check"],
    )


@then(
    "both commands exit 0 when thresholds are met and exit 1 on insufficient kill score or missing required checks"
)
def then_verify_thresholds(ctx: dict[str, object]) -> None:
    assert ctx["mut_ok"] == 0
    assert ctx["mut_ok_out"] == {
        "killed": 3,
        "timeout": 1,
        "survived": 1,
        "suspicious": 0,
        "total_scored": 5,
        "effective_killed": 4,
        "min_score": 80.0,
        "require_mutants": True,
        "score": 80.0,
        "passed": True,
    }
    assert ctx["mut_fail"] == 1
    assert ctx["bp_ok"].compliant is True  # type: ignore[attr-defined]
    assert ctx["bp_fail"].compliant is False  # type: ignore[attr-defined]
    assert ctx["bp_fail"].missing_checks == ("Missing Check",)  # type: ignore[attr-defined]


def test_parse_summary_format_and_zero_mutants(tmp_path: Path) -> None:
    counts = parse_mutmut_results_text("killed: 8\ntimeout: 1\nsurvived: 1\nsuspicious: 0\n")
    assert counts == {"killed": 8, "timeout": 1, "survived": 1, "suspicious": 0}
    frac_rep = evaluate_mutation_gate(killed=2, timeout=0, survived=1)
    assert frac_rep.to_dict()["score"] == 66.67
    assert "\n  " in frac_rep.to_json()
    assert frac_rep.format_text() == "FAIL: mutation-gate score=66.7% (2/3 effective killed, min=80.0%)"

    empty_rep = evaluate_mutation_gate(
        killed=0, timeout=0, survived=0, min_score=80.0, require_mutants=True
    )
    assert empty_rep.passed is False
    assert empty_rep.score == 100.0
    assert empty_rep.format_text() == "FAIL: mutation-gate score=100.0% (0/0 effective killed, min=80.0%)"

    ok_rep = evaluate_mutation_gate(killed=4, timeout=0, survived=1, min_score=80.0)
    assert ok_rep.passed is True
    assert ok_rep.format_text() == "OK: mutation-gate score=80.0% (4/5 effective killed, min=80.0%)"

    zero_file = tmp_path / "empty.txt"
    zero_file.write_text("", encoding="utf-8")
    assert main(["mutation-gate", "--results-file", str(zero_file), "--require-mutants"]) == 1
    assert main(["mutation-gate", "--results-file", str(zero_file)]) == 0


def test_branch_protection_runner_apply_and_404() -> None:
    calls: list[tuple[list[str], str | None]] = []

    def fake_gh(args: Sequence[str], *, input_text: str | None = None) -> tuple[int, str, str]:
        calls.append((list(args), input_text))
        if "--method" in args:
            return 0, "", ""
        return 0, json.dumps(
            {
                "required_status_checks": {"checks": [{"context": "CI"}]},
                "enforce_admins": True,
            }
        ), ""

    report = inspect_or_apply_branch_protection(
        repo="org/repo",
        branch="main",
        required_checks=["CI"],
        apply=True,
        runner=fake_gh,
    )
    assert report.compliant is True
    assert report.configured_checks == ("CI",)
    assert calls[0][0] == ["api", "--method", "PUT", "repos/org/repo/branches/main/protection", "--input", "-"]
    assert json.loads(calls[0][1] or "{}") == build_protection_payload(["CI"])

    def not_protected(args: Sequence[str], *, input_text: str | None = None) -> tuple[int, str, str]:
        return 1, "", "HTTP 404: Branch not protected"

    unprot = inspect_or_apply_branch_protection(
        repo="org/repo", branch="main", required_checks=["CI"], runner=not_protected
    )
    assert unprot.protected is False
    assert unprot.compliant is False
    assert unprot.missing_checks == ("CI",)
    assert unprot.to_dict()["repo"] == "org/repo"
    assert "\n  " in unprot.to_json()
    assert (
        unprot.format_text()
        == "FAIL: branch-protection org/repo@main (protected=False, enforce_admins=False, missing=['CI'])"
    )
    assert (
        report.format_text()
        == "OK: branch-protection org/repo@main (protected=True, enforce_admins=True, missing=[])"
    )


def test_specops_guard_cli_graph_and_commit_msg(tmp_path: Path, capsys: CaptureFixture[str]) -> None:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    assert main(["specops-guard", "--repo-root", str(repo_root), "--check-graph", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["passed"] is True

    fake_repo = tmp_path / "repo"
    refined_dir = fake_repo / "docs" / "project" / "backlog" / "refined"
    refined_dir.mkdir(parents=True)
    (refined_dir / "0001-sample.md").write_text("---\nid: '0001'\nstatus: Refined\n---\n", encoding="utf-8")
    msg_file = tmp_path / "COMMIT_EDITMSG"
    msg_file.write_text("feat: test\n", encoding="utf-8")
    assert main(["specops-guard", "--repo-root", str(fake_repo), "--verify-commit-msg", str(msg_file)]) == 1
    capsys.readouterr()

    assert main(["branch-protection", "--repo-root", str(tmp_path), "--check"]) == 1
    capsys.readouterr()


@settings(max_examples=25)
@given(
    killed=st.integers(min_value=0, max_value=200),
    timeout=st.integers(min_value=0, max_value=50),
    survived=st.integers(min_value=0, max_value=200),
    suspicious=st.integers(min_value=0, max_value=20),
    min_score=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
)
def test_mutation_score_monotonic_bounds(
    killed: int, timeout: int, survived: int, suspicious: int, min_score: float
) -> None:
    score = compute_mutation_score(
        killed=killed, timeout=timeout, survived=survived, suspicious=suspicious
    )
    assert 0.0 <= score <= 100.0
    rep = evaluate_mutation_gate(
        killed=killed,
        timeout=timeout,
        survived=survived,
        suspicious=suspicious,
        min_score=min_score,
        require_mutants=True,
    )
    total = killed + timeout + survived + suspicious
    if total == 0:
        assert rep.passed is False
    else:
        assert rep.passed is (score >= min_score)


def test_mutation_gate_invokes_mutmut_results_all_true(
    monkeypatch: MonkeyPatch,
    capsys: CaptureFixture[str],
) -> None:
    seen_cmds: list[list[str]] = []

    def fake_run(
        cmd: list[str],
        *,
        capture_output: bool,
        text: bool,
        check: bool,
    ) -> subprocess.CompletedProcess[str]:
        seen_cmds.append(list(cmd))
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=(
                "pkg.m_1: killed\n"
                "pkg.m_2: killed\n"
                "pkg.m_3: killed\n"
                "pkg.m_4: killed\n"
                "pkg.m_5: survived\n"
            ),
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    rc = main(["mutation-gate", "--min-score", "80", "--json"])
    assert rc == 0
    assert seen_cmds == [["uv", "run", "mutmut", "results", "--all", "true"]]
    payload = json.loads(capsys.readouterr().out)
    assert payload["killed"] == 4
    assert payload["survived"] == 1
    assert payload["score"] == 80.0
    assert payload["passed"] is True
