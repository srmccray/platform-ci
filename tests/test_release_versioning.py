"""Blackbox, BDD, and Hypothesis tests for release next-version and reusable-release.yml (TASK-0028)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main
from platform_ci.core import PlatformCiConfig
from platform_ci.release import (
    Version,
    classify_commit,
    format_tag,
    highest_bump,
    latest_tag,
    next_version,
    parse_tag,
    parse_version,
)

_REPO_ROOT = Path(__file__).resolve().parent.parent
if _REPO_ROOT.name == "mutants":
    _REPO_ROOT = _REPO_ROOT.parent


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)
    return proc.stdout


def _commit(repo: Path, rel: str, message: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(path.read_text(encoding="utf-8") + "x\n" if path.exists() else "x\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _init(repo: Path) -> Path:
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    return repo


def _next(repo: Path, capsys: CaptureFixture[str], *extra: str) -> dict[str, object]:
    rc = main(["release", "next-version", "--repo-root", str(repo), "--json", *extra])
    out = capsys.readouterr().out
    assert rc == 0
    data = json.loads(out)
    assert isinstance(data, dict)
    return data


@scenario(
    "features/release_versioning.feature",
    "Conventional commits since the last tag determine the next release",
)
def test_release_versioning_bdd() -> None:
    """Execute BDD scenario for release next-version."""


@bdd_given(
    "a provider repository tagged v0.2.0 followed by a feat commit and a docs commit",
    target_fixture="ctx",
)
def given_tagged_provider(tmp_path: Path) -> dict[str, object]:
    repo = _init(tmp_path / "provider")
    _commit(repo, "src/a.ts", "feat: first")
    _git(repo, "tag", "-a", "v0.2.0", "-m", "v0.2.0")
    _git(repo, "tag", "unrelated-tag")
    _commit(repo, "src/a.ts", "feat(task-0019): add createScheduledInvocation")
    _commit(repo, "docs/x.md", "docs(specops): record evidence")
    docs_only = _init(tmp_path / "docs-only")
    _commit(docs_only, "src/a.ts", "feat: first")
    _git(docs_only, "tag", "v0.2.0")
    _commit(docs_only, "docs/x.md", "docs(specops): refine TASK-0020")
    _commit(docs_only, "README.md", "chore: tidy")
    return {"repo": repo, "docs_only": docs_only}


@when("Dev runs `uv run platform-ci release next-version --json`")
def when_next_version(ctx: dict[str, object], capsys: CaptureFixture[str], tmp_path: Path) -> None:
    repo, docs_only = ctx["repo"], ctx["docs_only"]
    assert isinstance(repo, Path) and isinstance(docs_only, Path)
    ctx["out"] = _next(repo, capsys)
    ctx["docs_out"] = _next(docs_only, capsys)
    gh_out = tmp_path / "gh-output"
    main(["release", "next-version", "--repo-root", str(repo), "--github-output", str(gh_out)])
    ctx["text"] = capsys.readouterr().out
    ctx["gh_out"] = gh_out.read_text(encoding="utf-8")


@then(
    "the output reports current v0.2.0, next v0.3.0 and bump minor, and reports no release "
    "when only docs commits follow the tag"
)
def then_next_version(ctx: dict[str, object]) -> None:
    out, docs_out = ctx["out"], ctx["docs_out"]
    assert isinstance(out, dict) and isinstance(docs_out, dict)
    assert (out["current"], out["next"], out["bump"], out["release"]) == ("v0.2.0", "v0.3.0", "minor", True)
    assert out["version"] == "0.3.0" and len(str(out["sha"])) == 40
    assert (docs_out["release"], docs_out["next"], docs_out["current"]) == (False, None, "v0.2.0")
    assert ctx["text"] == "v0.2.0 -> v0.3.0 (minor)\n"
    assert "release=true\ntag=v0.3.0\nbump=minor\n" in str(ctx["gh_out"])


def test_path_scope_prefix_config_and_first_release(tmp_path: Path, capsys: CaptureFixture[str]) -> None:
    repo = _init(tmp_path / "identity")
    (repo / "pyproject.toml").write_text(
        "[tool.platform_ci.release]\n"
        'tag_prefix = "identity-client-v"\npath = "packages/identity-client"\n'
        'initial_version = "0.3.0"\nconsumers = ["srmccray/movie-ranking-v2", "srmccray/local-weather"]\n',
        encoding="utf-8",
    )
    _commit(repo, "src/service.py", "feat!: breaking service change outside the package")
    first = _next(repo, capsys)
    assert (first["release"], first["current"]) == (False, None)
    _commit(repo, "packages/identity-client/c.py", "fix(client): handle 401")
    first = _next(repo, capsys)
    assert (first["next"], first["bump"], first["current"]) == ("identity-client-v0.3.0", "patch", None)
    assert first["consumers"] == ["srmccray/movie-ranking-v2", "srmccray/local-weather"]
    _git(repo, "tag", "identity-client-v0.3.0")
    _git(repo, "tag", "v9.9.9")
    _commit(repo, "packages/identity-client/c.py", "feat(client)!: drop legacy token parsing")
    data = _next(repo, capsys)
    assert (data["current"], data["next"], data["bump"]) == ("identity-client-v0.3.0", "identity-client-v1.0.0", "major")
    whole = _next(repo, capsys, "--path", "", "--tag-prefix", "v")
    assert (whole["current"], whole["next"]) == ("v9.9.9", "v10.0.0")
    gh_out = tmp_path / "out"
    main(["release", "next-version", "--repo-root", str(repo), "--github-output", str(gh_out)])
    capsys.readouterr()
    text = gh_out.read_text(encoding="utf-8")
    assert "consumers=srmccray/movie-ranking-v2 srmccray/local-weather\n" in text
    assert "consumer-names=movie-ranking-v2,local-weather\n" in text


def test_cli_failures_and_no_release_text(tmp_path: Path, capsys: CaptureFixture[str]) -> None:
    assert main(["release", "next-version", "--repo-root", str(tmp_path), "--initial-version", "1.0"]) == 1
    assert "X.Y.Z" in capsys.readouterr().err
    assert main(["release", "next-version", "--repo-root", str(tmp_path / "missing")]) == 1
    assert "FAIL: git" in capsys.readouterr().err
    repo = _init(tmp_path / "r")
    _commit(repo, "a", "chore: nothing")
    _git(repo, "tag", "v1.0.0")
    _commit(repo, "a", "docs: more")
    assert main(["release", "next-version", "--repo-root", str(repo)]) == 0
    assert capsys.readouterr().out == "No release: no feat/fix/perf/revert/breaking commits since v1.0.0\n"
    assert main(["release"]) == 0
    assert "next-version" in capsys.readouterr().out


def test_classification_table() -> None:
    cases = {
        "feat: x": "minor",
        "feat(scope): x": "minor",
        "FEAT: x": "minor",
        "fix: x": "patch",
        "perf(db): x": "patch",
        "revert: x": "patch",
        "refactor!: x": "major",
        "feat(api)!: x": "major",
        "chore: x\n\nBREAKING CHANGE: removed y": "major",
        "fix: x\n\nBREAKING-CHANGE: removed y": "major",
        "docs: x": None,
        "chore(deps): x": None,
        "Merge pull request #1 from a/b": None,
        "feat:": None,
        "feat x": None,
        "": None,
        "fix: mentions BREAKING CHANGE: inline only": "patch",
    }
    for message, expected in cases.items():
        assert classify_commit(message) == expected, message


def test_version_parsing_and_config_defaults() -> None:
    assert parse_version("1.2.3") == Version(1, 2, 3)
    for bad in ("01.2.3", "1.2", "1.2.3.4", "v1.2.3", "a.b.c", ""):
        assert parse_version(bad) is None
    assert parse_tag("v1.2.3", "v") == Version(1, 2, 3)
    assert parse_tag("1.2.3", "v") is None
    assert latest_tag(["v0.9.0", "v0.10.0", "v0.2.0", "junk", " v0.10.1 "], "v") == ("v0.10.1", Version(0, 10, 1))
    assert latest_tag([], "v") is None
    with pytest.raises(ValueError):
        Version(1, 0, 0).bump("huge")
    cfg = PlatformCiConfig.from_pyproject(Path("/nonexistent")).release
    assert (cfg.tag_prefix, cfg.path, cfg.initial_version, cfg.consumers) == ("v", "", "0.1.0", ())
    assert "release" in PlatformCiConfig().invariants.bc_names


_versions = st.builds(Version, st.integers(0, 50), st.integers(0, 50), st.integers(0, 50))
_messages = st.lists(
    st.sampled_from(["feat: a", "fix: b", "docs: c", "chore: d", "perf: e", "feat!: f", "x\n\nBREAKING CHANGE: g", "test: h"]),
    max_size=8,
)


@settings(max_examples=150)
@given(current=_versions, messages=_messages)
def test_property_next_version_is_greater_and_order_independent(current: Version, messages: list[str]) -> None:
    result = next_version(current, messages, Version(0, 1, 0))
    classified = [m for m in messages if classify_commit(m)]
    assert (result is None) == (not classified)
    if result is not None:
        assert result[0] > current
        assert result[1] == highest_bump(messages)
        assert next_version(current, list(reversed(messages)), Version(0, 1, 0)) == result


@settings(max_examples=100)
@given(version=_versions, prefix=st.sampled_from(["v", "", "identity-client-v", "release/"]))
def test_property_tag_round_trip(version: Version, prefix: str) -> None:
    assert parse_tag(format_tag(version, prefix), prefix) == version
    assert next_version(None, ["fix: a"], version) == (version, "patch")


def test_reusable_release_workflow_contract(capsys: CaptureFixture[str]) -> None:
    text = (_REPO_ROOT / ".github" / "workflows" / "reusable-release.yml").read_text(encoding="utf-8")
    caller = (_REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "workflow_call:" in text and "permissions:\n  contents: write" in text
    assert "platform-ci release next-version" in text and "--github-output" in text
    assert "event_type=first-party-release" in text
    for key in ("client_payload[repo]", "client_payload[tag]", "client_payload[sha]", "client_payload[bump]"):
        assert key in text
    assert "concurrency:" not in text and "cancel-in-progress: false" in caller
    for forbidden in ("movie-ranking", "identity-service", "stephenmccray.com"):
        assert forbidden not in text
    assert "uses: ./.github/workflows/reusable-release.yml" in caller
    assert "github.event.workflow_run.conclusion == 'success'" in caller
    assert main(["supply-chain", "--repo-root", str(_REPO_ROOT)]) == 0
    capsys.readouterr()
