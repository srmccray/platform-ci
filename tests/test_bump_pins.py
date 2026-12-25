"""Blackbox, BDD, and Hypothesis tests for bump-pins, reusable-bump-pins.yml (TASK-0029) and reusable-update-pin-prs.yml (TASK-0032)."""

from __future__ import annotations

import difflib
import json
import subprocess
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main
from platform_ci.release import bump_files, bump_text, in_pin_surface, relock_targets
from platform_ci.specops_guard import is_first_party_pin_bump

_CI = "1" * 40
_CDK = "2" * 40
_NEW = "3" * 40
_REPO_ROOT = Path(__file__).resolve().parent.parent
if _REPO_ROOT.name == "mutants":
    _REPO_ROOT = _REPO_ROOT.parent

_FILES = {
    ".github/workflows/ci.yml": (
        "jobs:\n  ci:\n    steps:\n"
        f"      - uses: srmccray/platform-ci/actions/setup-toolchain@{_CI}\n"
        f"      - uses: srmccray/platform-cdk/.github/actions/x@{_CDK} # v0.2.0\n"
        f"      - uses: actions/checkout@{_CDK} # v7\n"
    ),
    "infra/package.json": (
        '{\n  "dependencies": {\n'
        f'    "@srmccray/platform-cdk": "git+https://github.com/srmccray/platform-cdk.git#{_CDK}",\n'
        '    "aws-cdk-lib": "2.279.0"\n  }\n}\n'
    ),
    "pyproject.toml": (
        "[tool.uv.sources]\n"
        f'platform-ci = {{ git = "https://github.com/srmccray/platform-ci.git", rev = "{_CI}" }}\n'
        f'cdk-py = {{ git = "https://github.com/srmccray/platform-cdk.git", rev = "{_CDK}" }}\n'
        "[tool.platform_ci.specops_guard]\n"
        'first_party_owners = ["srmccray"]\n'
    ),
    "Dockerfile": (
        "RUN uv pip install --require-hashes -r requirements.txt \\\n"
        f'    "pkg @ git+https://github.com/srmccray/platform-cdk.git@{_CDK}#subdirectory=py" \\\n'
        "    && true\n"
    ),
    "docs/history.md": f"Released srmccray/platform-cdk at {_CDK}.\n",
    "infra/node_modules/x/package.json": f'"git+https://github.com/srmccray/platform-cdk.git#{_CDK}"\n',
}


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


@scenario(
    "features/bump_pins.feature",
    "A provider release rewrites only that provider's pins in a consumer",
)
def test_bump_pins_bdd() -> None:
    """Execute BDD scenario for bump-pins."""


@bdd_given(
    "a consumer pinning srmccray/platform-ci and srmccray/platform-cdk in workflows, "
    "package.json, pyproject.toml and a Dockerfile",
    target_fixture="ctx",
)
def given_consumer(tmp_path: Path) -> dict[str, object]:
    repo = tmp_path / "consumer"
    for rel, text in _FILES.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    (repo / ".gitignore").write_text("", encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "add", "-f", "infra/node_modules/x/package.json")
    return {"repo": repo}


@when("Dev runs `uv run platform-ci bump-pins --repo srmccray/platform-cdk --sha <new-sha> --tag v0.3.0 --json`")
def when_bump(ctx: dict[str, object], capsys: CaptureFixture[str], tmp_path: Path) -> None:
    repo = ctx["repo"]
    assert isinstance(repo, Path)
    args = ["bump-pins", "--repo-root", str(repo), "--repo", "srmccray/platform-cdk", "--sha", _NEW, "--tag", "v0.3.0"]
    gh_out = tmp_path / "gh-out"
    assert main([*args, "--json", "--github-output", str(gh_out)]) == 0
    ctx["first"] = json.loads(capsys.readouterr().out)
    ctx["gh_out"] = gh_out.read_text(encoding="utf-8")
    assert main([*args, "--json"]) == 0
    ctx["second"] = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    ctx["second_text"] = capsys.readouterr().out


@then(
    "only the platform-cdk pins carry the new SHA, platform-ci pins are unchanged, "
    "and a second run reports no changes"
)
def then_only_cdk(ctx: dict[str, object]) -> None:
    repo, first, second = ctx["repo"], ctx["first"], ctx["second"]
    assert isinstance(repo, Path) and isinstance(first, dict) and isinstance(second, dict)
    assert first["changed_files"] == [".github/workflows/ci.yml", "Dockerfile", "infra/package.json", "pyproject.toml"]
    assert (first["node_dirs"], first["python_changed"], first["changed"]) == (["infra"], True, True)
    assert "changed=true\nnode-dirs=infra\npython=true\n" == ctx["gh_out"]
    ci = (repo / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert f"setup-toolchain@{_CI}\n" in ci
    assert f"platform-cdk/.github/actions/x@{_NEW} # v0.3.0\n" in ci
    assert f"actions/checkout@{_CDK} # v7" in ci
    pkg = (repo / "infra/package.json").read_text(encoding="utf-8")
    assert f"platform-cdk.git#{_NEW}\"," in pkg and "#" not in pkg.split(_NEW, 1)[1].split("\n", 1)[0]
    py = (repo / "pyproject.toml").read_text(encoding="utf-8")
    assert f'rev = "{_CI}" }}\n' in py and f'rev = "{_NEW}" }} # v0.3.0\n' in py
    docker = (repo / "Dockerfile").read_text(encoding="utf-8")
    assert f"@{_NEW}#subdirectory=py\" \\\n" in docker
    assert _CDK in (repo / "docs/history.md").read_text(encoding="utf-8")
    assert _CDK in (repo / "infra/node_modules/x/package.json").read_text(encoding="utf-8")
    assert second["changed"] is False and second["changed_files"] == []
    assert ctx["second_text"] == "No srmccray/platform-cdk pins to change.\n"


def test_input_validation_and_owner_allowlist(tmp_path: Path, capsys: CaptureFixture[str]) -> None:
    repo = tmp_path / "c"
    repo.mkdir()
    (repo / "pyproject.toml").write_text('[tool.platform_ci.specops_guard]\nfirst_party_owners = ["SRMcCray"]\n', encoding="utf-8")
    _git(repo, "init", "-q")
    base = ["bump-pins", "--repo-root", str(repo)]
    bad = [
        (["--repo", "nope", "--sha", _NEW, "--tag", "v1"], "--repo must be owner/name"),
        (["--repo", "srmccray/x", "--sha", "abc", "--tag", "v1"], "--sha must be"),
        (["--repo", "srmccray/x", "--sha", "A" * 40, "--tag", "v1"], "--sha must be"),
        (["--repo", "srmccray/x", "--sha", _NEW, "--tag", "v1;rm -rf"], "--tag may only"),
        (["--repo", "evil/x", "--sha", _NEW, "--tag", "v1"], "not owned by a configured"),
    ]
    for extra, message in bad:
        assert main([*base, *extra]) == 1
        assert message in capsys.readouterr().err
    assert main([*base, "--repo", "srmccray/x", "--sha", _NEW, "--tag", "v1"]) == 0
    assert "No srmccray/x pins" in capsys.readouterr().out
    assert main(["bump-pins", "--repo-root", str(tmp_path / "missing"), "--repo", "a/b", "--sha", _NEW, "--tag", "v1"]) == 1
    assert "FAIL: git" in capsys.readouterr().err


def test_pin_surface_repo_boundaries_and_relock_targets() -> None:
    for path in (".github/workflows/a.yaml", ".github/actions/x/action.yml", "actions/setup/action.yml",
                 "package.json", "web/package.json", "pyproject.toml", "packages/c/pyproject.toml",
                 "Dockerfile", "Dockerfile.lambda", "svc/Dockerfile"):
        assert in_pin_surface(path), path
    for path in ("README.md", "docs/x.yml", "uv.lock", "infra/package-lock.json", "infra/node_modules/a/package.json",
                 ".worktrees/t/pyproject.toml", "cdk.out/package.json", "mutants/pyproject.toml", ".github/actions/x/README.md"):
        assert not in_pin_surface(path), path
    line = f"uses: srmccray/platform-ci@{_CI}\n"
    assert bump_text(line, "srmccray/platform-ci", _NEW, "v1", path="a.yml") == f"uses: srmccray/platform-ci@{_NEW} # v1\n"
    assert bump_text(line, "srmccray/platform-c", _NEW, "v1", path="a.yml") == line
    assert bump_text(line.replace("platform-ci", "platform-cicd"), "srmccray/platform-ci", _NEW, "v1") == line.replace("platform-ci", "platform-cicd")
    assert bump_text("srmccray/platform-ci has no sha\n", "srmccray/platform-ci", _NEW, "v1") == "srmccray/platform-ci has no sha\n"
    yml_run = f"  run: echo srmccray/platform-ci@{_CI}\r\n"
    assert bump_text(yml_run, "srmccray/platform-ci", _NEW, "v1", path="a.yml") == yml_run.replace(_CI, _NEW)
    assert bump_files([("README.md", line), ("a.yml", "x\n")], "srmccray/platform-ci", _NEW, "v1") == {}
    assert relock_targets(["package.json", "web/package.json", "a.yml"]) == ((".", "web"), False)
    assert relock_targets(["packages/c/pyproject.toml"]) == ((), True)


def _as_diff(path: str, old: str, new: str) -> str:
    lines = difflib.unified_diff(old.splitlines(), new.splitlines(), f"a/{path}", f"b/{path}", n=0, lineterm="")
    return f"diff --git a/{path} b/{path}\n" + "\n".join(lines) + "\n"


_sha = st.text(alphabet="0123456789abcdef", min_size=40, max_size=40)
_noise = st.text(alphabet=st.characters(min_codepoint=32, max_codepoint=126), max_size=40)


@settings(max_examples=80)
@given(old=_sha, new=_sha, noise=st.lists(_noise, max_size=5), tag=st.from_regex(r"v[0-9]\.[0-9]{1,2}\.[0-9]", fullmatch=True),
       path=st.sampled_from([".github/workflows/ci.yml", "pyproject.toml", "infra/package.json", "Dockerfile"]))
def test_property_bump_is_idempotent_scoped_and_gate_clean(old: str, new: str, noise: list[str], tag: str, path: str) -> None:
    pins = [
        f"      - uses: srmccray/platform-ci/actions/a@{old}",
        f'platform-ci = {{ git = "https://github.com/srmccray/platform-ci.git", rev = "{old}" }}',
        f'    "@srmccray/platform-ci": "git+https://github.com/srmccray/platform-ci.git#{old}",',
    ]
    text = "\n".join([*noise, *pins, *noise]) + "\n"
    once = bump_text(text, "srmccray/platform-ci", new, tag, path=path)
    assert bump_text(once, "srmccray/platform-ci", new, tag, path=path) == once
    for before, after in zip(text.splitlines(), once.splitlines(), strict=True):
        if "srmccray/platform-ci" not in before.lower():
            assert before == after
    if once != text:
        assert is_first_party_pin_bump(_as_diff(path, text, once), ["srmccray"]).is_pin_bump is True


def _run_scripts(text: str) -> list[str]:
    """Return the bodies of every ``run:`` step (block or inline) in a workflow."""
    lines = text.splitlines()
    scripts: list[str] = []
    for i, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped.startswith(("run:", "- run:")):
            continue
        rest = stripped.split("run:", 1)[1].strip()
        if rest != "|":
            scripts.append(rest)
            continue
        indent = len(line) - len(stripped)
        body = [nxt for nxt in _block(lines[i + 1 :], indent)]
        scripts.append("\n".join(body))
    return scripts


def _block(lines: list[str], indent: int) -> list[str]:
    out: list[str] = []
    for nxt in lines:
        if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
            break
        out.append(nxt)
    return out


def test_reusable_bump_pins_workflow_contract(capsys: CaptureFixture[str]) -> None:
    text = (_REPO_ROOT / ".github" / "workflows" / "reusable-bump-pins.yml").read_text(encoding="utf-8")
    assert "workflow_call:" in text and "permissions:\n  contents: read" in text
    assert "concurrency:" not in text
    assert 'platform-ci bump-pins --repo "$REPO" --sha "$SHA" --tag "$TAG"' in text
    assert "--ignore-scripts" in text and "uv run platform-ci supply-chain" in text
    assert "permission-workflows: write" in text
    assert 'if [ "$BUMP" = "major" ]' in text and '--auto "--$MERGE_METHOD"' in text
    scripts = _run_scripts(text)
    assert len(scripts) == 5 and any("gh pr create" in s for s in scripts)
    assert all("${{" not in script for script in scripts), "pass inputs to run: via env"
    assert any("${{" in s for s in _run_scripts("      - run: echo ${{ inputs.x }}\n"))
    for forbidden in ("movie-ranking", "identity-service", "stephenmccray.com"):
        assert forbidden not in text
    assert main(["supply-chain", "--repo-root", str(_REPO_ROOT)]) == 0
    capsys.readouterr()


def test_reusable_update_pin_prs_workflow_contract(capsys: CaptureFixture[str]) -> None:
    text = (_REPO_ROOT / ".github" / "workflows" / "reusable-update-pin-prs.yml").read_text(encoding="utf-8")
    assert "workflow_call:" in text and "permissions:\n  contents: read" in text
    assert "concurrency:" not in text
    assert "actions/create-github-app-token@" in text and "permission-workflows: write" in text
    assert "GH_TOKEN: ${{ steps.app-token.outputs.token }}" in text
    scripts = _run_scripts(text)
    assert len(scripts) == 2
    script = scripts[-1]
    assert "${{" not in script, "pass inputs to run: via env"
    assert "startswith($ENV.PREFIX)" in script and ".autoMergeRequest != null" in script
    assert "(.isCrossRepository | not)" in script
    assert 'gh api -X PUT "repos/$REPO/pulls/$n/update-branch"' in script
    assert "if out=$(gh api" in script and "::notice::" in script
    assert "default: platform-pins/" in text and "default: main" in text
    for forbidden in ("movie-ranking", "identity-service", "stephenmccray.com"):
        assert forbidden not in text
    assert main(["supply-chain", "--repo-root", str(_REPO_ROOT)]) == 0
    capsys.readouterr()
