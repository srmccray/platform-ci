"""Bootstrap merges consumer CUSTOM INVARIANTS and stops scaffolding scripts/hooks (TASK-0023)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.scaffold import bootstrap_repository, merge_agents_custom_invariants

scenarios("features/bootstrap_merge.feature")

_SHA = "a" * 40
_CONSUMER_RULES = (
    "4. **Small-PR Discipline (`ADR-0013`)**: Keep PRs focused.",
    "5. **Locked Versions (`ADR-0014`)**: Never unpin dependencies.",
    "6. **Worktree Telemetry (`ADR-0015`)**: Emit structured logs.",
    "7. **Single-Commit Batching**: Squash cleanly.",
    "8. **Upstream-First Shared Platform**: Land CI changes upstream first.",
    "9. **Never Bootstrap Blindly**: Use --check before writing.",
)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


@bdd_given(
    "a consumer AGENTS.md whose CUSTOM INVARIANTS block holds consumer rules 4 through 9",
    target_fixture="ctx",
)
def given_consumer_agents(tmp_path: Path) -> dict[str, object]:
    repo = tmp_path / "consumer"
    repo.mkdir()
    rules_body = "\n".join(_CONSUMER_RULES)
    (repo / "AGENTS.md").write_text(
        f"# Consumer\n\n<!-- BEGIN CUSTOM INVARIANTS -->\n{rules_body}\n<!-- END CUSTOM INVARIANTS -->\n",
        encoding="utf-8",
    )
    return {"repo": repo}


@when("Dev runs platform-ci bootstrap without --force")
def when_run_bootstrap(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo = ctx["repo"]
    assert isinstance(repo, Path)
    ctx["first_rc"] = main(["bootstrap", "--dir", str(repo), "--ci-sha", _SHA, "--json"])
    ctx["first_out"] = json.loads(capsys.readouterr().out)
    ctx["second_rc"] = main(["bootstrap", "--dir", str(repo), "--ci-sha", _SHA, "--json"])
    ctx["second_out"] = json.loads(capsys.readouterr().out)
    ctx["check_rc"] = main(["bootstrap", "--dir", str(repo), "--ci-sha", _SHA, "--check"])
    capsys.readouterr()


@then(
    "every consumer rule is still present and the platform-ci rules appear once, repo-qualified"
)
def then_rules_preserved(ctx: dict[str, object]) -> None:
    repo = ctx["repo"]
    assert isinstance(repo, Path)
    assert ctx["first_rc"] == 0
    agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
    for rule in _CONSUMER_RULES:
        assert rule in agents
    for adr in ("platform-ci ADR-0013", "platform-ci ADR-0014", "platform-ci ADR-0015"):
        assert agents.count(adr) == 1
    assert "<!-- platform-ci:begin -->" in agents
    assert "<!-- platform-ci:end -->" in agents


@then("a second run reports no AGENTS.md drift")
def then_second_run_idempotent(ctx: dict[str, object]) -> None:
    assert ctx["second_rc"] == 0
    assert ctx["second_out"] == {
        "target_dir": str(Path(str(ctx["repo"])).resolve()),
        "ci_sha": _SHA,
        "dry_run": False,
        "check_only": False,
        "written": [],
        "drifted": [],
        "compliant": True,
    }
    assert ctx["check_rc"] == 0


@bdd_given("a consumer that installs hooks with platform-ci hooks install", target_fixture="hook_ctx")
def given_hooks_consumer(tmp_path: Path) -> dict[str, object]:
    repo = tmp_path / "svc"
    repo.mkdir()
    _git(repo, "init")
    assert main(["bootstrap", "--dir", str(repo), "--ci-sha", _SHA]) == 0
    assert main(["hooks", "install", "--repo", str(repo)]) == 0
    return {"repo": repo}


@when("Dev runs platform-ci bootstrap --check")
def when_check_bootstrap(hook_ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo = hook_ctx["repo"]
    assert isinstance(repo, Path)
    hook_ctx["check_rc"] = main(["bootstrap", "--dir", str(repo), "--ci-sha", _SHA, "--check", "--json"])
    hook_ctx["check_out"] = json.loads(capsys.readouterr().out)


@then("scripts/hooks/* is not reported as drift")
def then_no_hooks_drift(hook_ctx: dict[str, object]) -> None:
    repo = hook_ctx["repo"]
    assert isinstance(repo, Path)
    assert hook_ctx["check_rc"] == 0
    out = hook_ctx["check_out"]
    assert isinstance(out, dict)
    assert out["drifted"] == []
    assert not (repo / "scripts" / "hooks").exists()


def test_bootstrap_replaces_stale_platform_ci_subblock_without_touching_consumer_lines(
    tmp_path: Path,
) -> None:
    (tmp_path / "AGENTS.md").write_text(
        "# Custom\n\n<!-- BEGIN CUSTOM INVARIANTS -->\n"
        "4. **Keep Me**: stays intact.\n"
        "<!-- platform-ci:begin -->\nstale-platform-ci\n<!-- platform-ci:end -->\n"
        "<!-- END CUSTOM INVARIANTS -->\n",
        encoding="utf-8",
    )
    rep = bootstrap_repository(tmp_path, ci_sha=_SHA)
    assert "AGENTS.md" in rep.written
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "4. **Keep Me**: stays intact." in text
    assert "stale-platform-ci" not in text
    assert text.count("platform-ci ADR-0013") == 1


_rule = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .:*`-\\()",
    min_size=3,
    max_size=40,
).filter(lambda s: s.strip() and "<!--" not in s and "-->" not in s)


@settings(max_examples=30)
@given(st.lists(_rule, min_size=1, max_size=6))
def test_consumer_rules_preserved_in_order_and_idempotent(rules: list[str]) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        numbered = [f"{i + 4}. {r.strip()}" for i, r in enumerate(rules)]
        (root / "AGENTS.md").write_text(
            "# Manual\n\n<!-- BEGIN CUSTOM INVARIANTS -->\n"
            + "\n".join(numbered)
            + "\n<!-- END CUSTOM INVARIANTS -->\n",
            encoding="utf-8",
        )
        first = bootstrap_repository(root, ci_sha=_SHA)
        assert first.compliant is True and "AGENTS.md" in first.written
        merged = (root / "AGENTS.md").read_text(encoding="utf-8")
        positions = [merged.index(line) for line in numbered]
        assert positions == sorted(positions)
        for adr in ("platform-ci ADR-0013", "platform-ci ADR-0014", "platform-ci ADR-0015"):
            assert merged.count(adr) == 1
        second = bootstrap_repository(root, ci_sha=_SHA)
        assert second.compliant is True and second.written == ()


_fragment = st.one_of(
    st.text(max_size=40),
    st.sampled_from(
        [
            "<!-- BEGIN CUSTOM INVARIANTS -->",
            "<!-- END CUSTOM INVARIANTS -->",
            "<!-- platform-ci:begin -->",
            "<!-- platform-ci:end -->",
            "\n",
        ]
    ),
)


@settings(max_examples=50)
@given(st.one_of(st.none(), st.lists(_fragment, max_size=8).map("".join)))
def test_merge_agents_custom_invariants_is_idempotent_for_any_input(text: str | None) -> None:
    once = merge_agents_custom_invariants(text)
    assert merge_agents_custom_invariants(once) == once
