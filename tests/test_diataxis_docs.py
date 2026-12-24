"""Blackbox, BDD, and Hypothesis tests for Diataxis docs and CLI/config/workflow parity."""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import build_parser, main
from platform_ci.core import (
    AwsPreflightConfig,
    BranchProtectionConfig,
    InvariantsConfig,
    SpecopsGuardConfig,
    SupplyChainConfig,
)
from platform_ci.scaffold import rewrite_markdown_link

_SUBCOMMANDS = (
    "invariants",
    "supply-chain",
    "dependency-audit",
    "specops-guard",
    "mutation-gate",
    "branch-protection",
    "aws-preflight",
    "smoke-check",
    "lambda-smoke",
    "build-docs",
    "hooks",
    "bootstrap",
)
_FLAG_RE = re.compile(r"(?<![a-z0-9-(])(--[a-z0-9][a-z0-9-]*)")
_MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


@scenario(
    "features/diataxis_docs.feature",
    "Diataxis documentation builds cleanly with complete CLI and migration coverage",
)
def test_diataxis_docs_bdd() -> None:
    """Execute BDD scenario for Diataxis documentation build and link integrity."""


@bdd_given("updated CLI reference, bootstrap how-to, and polyrepo migration docs", target_fixture="ctx")
def given_docs_tree(tmp_path: Path) -> dict[str, object]:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    return {"repo_root": repo_root, "out_dir": tmp_path / "site"}


@when("Dev runs `uv run spec-ops docs build` and `uv run platform-ci build-docs --out site`")
def when_verify_links_and_build(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo_root = ctx["repo_root"]
    out_dir = ctx["out_dir"]
    assert isinstance(repo_root, Path) and isinstance(out_dir, Path)

    ctx["links_rc"] = main(["invariants", "--links", "--repo-root", str(repo_root)])
    capsys.readouterr()
    ctx["build_rc"] = main(
        [
            "build-docs",
            "--docs-dir",
            str(repo_root / "docs"),
            "--out",
            str(out_dir),
            "--base-url",
            "/platform-ci/",
            "--site-title",
            "platform-ci",
        ]
    )
    capsys.readouterr()


@then("both commands exit 0 with zero broken relative Markdown links")
def then_assert_docs_built(ctx: dict[str, object]) -> None:
    repo_root = ctx["repo_root"]
    out_dir = ctx["out_dir"]
    assert isinstance(repo_root, Path) and isinstance(out_dir, Path)
    assert ctx["links_rc"] == 0
    assert ctx["build_rc"] == 0

    assert (out_dir / "index.html").is_file()
    assert (out_dir / "reference" / "cli.html").is_file()
    assert (out_dir / "reference" / "workflows-and-config.html").is_file()
    assert (out_dir / "how-to" / "agent-new-project-onboarding.html").is_file()
    assert (out_dir / "how-to" / "bootstrap-project.html").is_file()
    assert (out_dir / "how-to" / "migrate-existing-polyrepo-service.html").is_file()
    assert (out_dir / "tutorials" / "01-getting-started.html").is_file()


def _extract_help_flags(subcommand: str, capsys: CaptureFixture[str]) -> set[str]:
    try:
        main([subcommand, "--help"])
    except SystemExit:
        pass
    out = capsys.readouterr().out
    return {flag for flag in _FLAG_RE.findall(out) if flag != "--help"}


def _extract_yaml_block_keys(yaml_text: str, section: str) -> set[str]:
    keys: set[str] = set()
    lines = yaml_text.splitlines()
    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped == f"{section}:":
            base_indent = len(line) - len(stripped)
            expected_indent: int | None = None
            for sub in lines[idx + 1 :]:
                if not sub.strip() or sub.lstrip().startswith("#"):
                    continue
                sub_indent = len(sub) - len(sub.lstrip())
                if sub_indent <= base_indent:
                    break
                if expected_indent is None:
                    expected_indent = sub_indent
                if sub_indent == expected_indent:
                    key = sub.strip().split(":", 1)[0].strip()
                    if key:
                        keys.add(key)
    return keys


@scenario(
    "features/diataxis_docs.feature",
    "Polyrepo agent onboarding docs and technical references stay 100% synchronized "
    "with CLI, config, actions, and workflows",
)
def test_polyrepo_docs_contract_parity_bdd() -> None:
    """Execute BDD scenario verifying CLI, config, action, workflow, and README doc parity."""


@bdd_given(
    "root README.md, agent onboarding playbook, CLI reference, and workflows-and-config reference",
    target_fixture="doc_ctx",
)
def given_polyrepo_docs() -> dict[str, object]:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    return {
        "repo_root": repo_root,
        "readme": (repo_root / "README.md").read_text(encoding="utf-8"),
        "onboarding": (repo_root / "docs/how-to/agent-new-project-onboarding.md").read_text(
            encoding="utf-8"
        ),
        "cli_ref": (repo_root / "docs/reference/cli.md").read_text(encoding="utf-8"),
        "wf_ref": (repo_root / "docs/reference/workflows-and-config.md").read_text(
            encoding="utf-8"
        ),
    }


@when(
    "Robin verifies CLI help flags, PlatformCiConfig dataclass fields, "
    "composite action inputs, reusable workflow inputs, and Markdown links"
)
def when_audit_doc_parity(doc_ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo_root = doc_ctx["repo_root"]
    assert isinstance(repo_root, Path)
    doc_ctx["cli_flags"] = {cmd: _extract_help_flags(cmd, capsys) for cmd in _SUBCOMMANDS}

    action_inputs: dict[str, set[str]] = {}
    for action_yml in sorted((repo_root / "actions").glob("*/action.yml")):
        action_inputs[action_yml.parent.name] = _extract_yaml_block_keys(
            action_yml.read_text(encoding="utf-8"), "inputs"
        )
    doc_ctx["action_inputs"] = action_inputs

    wf_inputs: dict[str, set[str]] = {}
    for wf_yml in sorted((repo_root / ".github/workflows").glob("reusable-*.yml")):
        text = wf_yml.read_text(encoding="utf-8")
        wf_inputs[wf_yml.name] = _extract_yaml_block_keys(text, "inputs") | _extract_yaml_block_keys(
            text, "secrets"
        )
    doc_ctx["wf_inputs"] = wf_inputs


@then(
    "every CLI flag, config field, action input, and workflow input is documented "
    "with zero stale flags or broken links"
)
def then_assert_zero_doc_drift(doc_ctx: dict[str, object]) -> None:
    repo_root = doc_ctx["repo_root"]
    readme = str(doc_ctx["readme"])
    onboarding = str(doc_ctx["onboarding"])
    cli_ref = str(doc_ctx["cli_ref"])
    wf_ref = str(doc_ctx["wf_ref"])
    cli_flags = doc_ctx["cli_flags"]
    action_inputs = doc_ctx["action_inputs"]
    wf_inputs = doc_ctx["wf_inputs"]

    assert isinstance(repo_root, Path)
    assert isinstance(cli_flags, dict)
    assert isinstance(action_inputs, dict)
    assert isinstance(wf_inputs, dict)

    assert len(readme.splitlines()) < 400
    assert len(onboarding.splitlines()) < 400
    assert "agent-new-project-onboarding.md" in readme
    for target in _MD_LINK_RE.findall(readme):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        clean = target.split("#", 1)[0]
        assert (repo_root / clean).exists(), f"Broken README link: {target}"

    cli_rows = {
        line.split("|")[1].strip().strip("`"): line
        for line in cli_ref.splitlines()
        if line.startswith("| `")
    }
    for cmd, real_flags in cli_flags.items():
        assert cmd in cli_rows, f"docs/reference/cli.md missing row for {cmd}"
        doc_flags = set(_FLAG_RE.findall(cli_rows[cmd].split("|")[2]))
        missing = real_flags - doc_flags
        stale = doc_flags - real_flags
        assert not missing, f"{cmd} missing flags in cli.md: {sorted(missing)}"
        assert not stale, f"{cmd} stale/ghost flags in cli.md: {sorted(stale)}"

    for cfg_cls in (
        InvariantsConfig,
        SupplyChainConfig,
        SpecopsGuardConfig,
        AwsPreflightConfig,
        BranchProtectionConfig,
    ):
        for field in dataclasses.fields(cfg_cls):
            assert f"`{field.name}`" in wf_ref, (
                f"workflows-and-config.md missing {cfg_cls.__name__}.{field.name}"
            )

    for name, keys in action_inputs.items():
        for key in keys:
            assert f"`{key}`" in wf_ref, f"workflows-and-config.md missing action {name} input {key}"

    for name, keys in wf_inputs.items():
        for key in keys:
            assert f"`{key}`" in wf_ref, f"workflows-and-config.md missing workflow {name} key {key}"


def test_cli_reference_documents_all_registered_subcommands() -> None:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    cli_ref = (repo_root / "docs/reference/cli.md").read_text(encoding="utf-8")
    help_text = build_parser().format_help()
    for cmd in _SUBCOMMANDS:
        assert cmd in help_text, f"CLI parser missing subcommand {cmd}"
        assert f"`{cmd}`" in cli_ref, f"docs/reference/cli.md missing subcommand `{cmd}`"


@settings(max_examples=25)
@given(
    section=st.sampled_from(["tutorials", "how-to", "reference", "explanation"]),
    slug=st.text(alphabet="abcdef-", min_size=1, max_size=12),
)
def test_diataxis_link_rewriting_preserves_quadrant(section: str, slug: str) -> None:
    rewritten = rewrite_markdown_link(f"{section}/{slug}.md")
    assert rewritten == f"{section}/{slug}.html"
