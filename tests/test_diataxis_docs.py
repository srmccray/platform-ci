"""Blackbox, BDD, and Hypothesis tests for Diataxis docs and CLI reference coverage."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import build_parser, main
from platform_ci.scaffold import rewrite_markdown_link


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
    assert (out_dir / "how-to" / "bootstrap-project.html").is_file()
    assert (out_dir / "how-to" / "migrate-existing-polyrepo-service.html").is_file()
    assert (out_dir / "tutorials" / "01-getting-started.html").is_file()


def test_cli_reference_documents_all_registered_subcommands() -> None:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    cli_ref = (repo_root / "docs/reference/cli.md").read_text(encoding="utf-8")
    help_text = build_parser().format_help()
    expected = (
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
    for cmd in expected:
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
