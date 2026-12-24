"""Frontdoor BDD and Hypothesis property tests for platform_ci.core and CLI dispatch."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.core import (
    CheckReport,
    Finding,
    PlatformCiConfig,
    as_str_list,
    normalize_id,
    parse_frontmatter,
)

scenarios("features/core_config.feature")


@bdd_given("a repository with a pyproject.toml defining [tool.platform_ci] overrides", target_fixture="repo_dir")
def given_repo_with_overrides(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        """
[tool.platform_ci.invariants]
source_roots = ["src", "web"]
grandfathered = ["web/src/api/schema.generated.ts"]
max_lines = 450
warn_lines = 380
bc_names = ["core", "catalog"]
[tool.platform_ci.invariants.allowed_bc_deps]
core = []
catalog = ["core"]

[tool.platform_ci.supply_chain]
node_dirs = ["infra", "web"]
git_sha_packages = ["identity-client"]

[tool.platform_ci.aws]
stack_prefix = "MovieRankingV2Stack"
region = "us-west-2"
""".strip(),
        encoding="utf-8",
    )
    return tmp_path


@when("Dev runs `uv run platform-ci --version` and loads PlatformCiConfig", target_fixture="cli_and_cfg")
def when_run_version_and_load_config(
    repo_dir: Path, capsys: CaptureFixture[str]
) -> tuple[int, str, PlatformCiConfig]:
    code = main(["--version"])
    out = capsys.readouterr().out
    cfg = PlatformCiConfig.from_pyproject(repo_dir)
    return code, out, cfg


@then("the CLI exits 0 without importing boto3 and PlatformCiConfig reflects the configured overrides")
def then_cli_and_config_valid(cli_and_cfg: tuple[int, str, PlatformCiConfig]) -> None:
    code, out, cfg = cli_and_cfg
    assert code == 0
    assert "platform-ci 0.1.0" in out
    assert "boto3" not in sys.modules
    assert cfg.invariants.source_roots == ("src", "web")
    assert cfg.invariants.grandfathered == ("web/src/api/schema.generated.ts",)
    assert cfg.invariants.max_lines == 450
    assert cfg.invariants.warn_lines == 380
    assert cfg.invariants.deps_for("core") == frozenset()
    assert cfg.invariants.deps_for("catalog") == frozenset({"core"})
    assert cfg.invariants.deps_for("unknown") == frozenset()
    assert cfg.supply_chain.node_dirs == ("infra", "web")
    assert cfg.supply_chain.git_sha_packages == ("identity-client",)
    assert cfg.aws.stack_prefix == "MovieRankingV2Stack"
    assert cfg.aws.region == "us-west-2"


def test_default_config_when_pyproject_missing(tmp_path: Path) -> None:
    """PlatformCiConfig returns defaults when pyproject.toml is missing or malformed."""
    cfg = PlatformCiConfig.from_pyproject(tmp_path)
    assert cfg.invariants.max_lines == 499
    assert cfg.invariants.warn_lines == 400
    assert cfg.invariants.deps_for("core") is None
    assert cfg.invariants.css_styles_dir == "web/src/styles"
    assert cfg.supply_chain.node_dirs == ("infra", "web")
    assert cfg.aws.region == "us-east-1"
    assert cfg.branch_protection.branch == "main"
    assert cfg.branch_protection.required_checks == ("SpecOps Invariant & Health Check",)

    (tmp_path / "pyproject.toml").write_text('tool = "invalid"\n', encoding="utf-8")
    assert PlatformCiConfig.from_pyproject(tmp_path) == PlatformCiConfig()

    (tmp_path / "pyproject.toml").write_text('[tool]\nplatform_ci = "bad"\n', encoding="utf-8")
    assert PlatformCiConfig.from_pyproject(tmp_path) == PlatformCiConfig()

    (tmp_path / "pyproject.toml").write_text(
        """
[tool.platform_ci]
invariants = "bad"
supply_chain = "bad"
aws = "bad"
branch_protection = "bad"
""".strip(),
        encoding="utf-8",
    )
    assert PlatformCiConfig.from_pyproject(tmp_path) == PlatformCiConfig()


def test_full_config_overrides_and_models_formatting(tmp_path: Path) -> None:
    """Every field in [tool.platform_ci.*] and Finding.format_text() behaves deterministically."""
    (tmp_path / "pyproject.toml").write_text(
        """
[tool.platform_ci.invariants]
source_roots = ["app"]
source_exts = [".py"]
ignore_dirs = ["build"]
grandfathered = ["app/gen.py"]
max_lines = 300
warn_lines = 250
bc_names = ["core", "api"]
extra_domain_modules = ["app/extra.py"]
forbidden_domain_imports = ["requests"]
css_styles_dir = "app/styles"
[tool.platform_ci.invariants.allowed_bc_deps]
core = []
api = ["core"]

[tool.platform_ci.supply_chain]
node_dirs = ["."]
cdn_html_globs = ["public/index.html"]
git_sha_packages = ["shared-lib"]

[tool.platform_ci.aws]
region = "eu-west-1"
stack_prefix = "CustomStack"
ssm_prefix = "custom/prod"
function_name = "custom-fn"
ecr_repo_name = "custom-repo"
bucket_prefix = "customstack"

[tool.platform_ci.branch_protection]
repo = "org/repo"
branch = "release"
required_checks = ["CI Gate", "Migration Gate"]
""".strip(),
        encoding="utf-8",
    )
    cfg = PlatformCiConfig.from_pyproject(tmp_path)
    assert cfg.invariants.source_exts == (".py",)
    assert cfg.invariants.ignore_dirs == ("build",)
    assert cfg.invariants.extra_domain_modules == ("app/extra.py",)
    assert cfg.invariants.forbidden_domain_imports == ("requests",)
    assert cfg.invariants.css_styles_dir == "app/styles"
    assert cfg.supply_chain.cdn_html_globs == ("public/index.html",)
    assert cfg.aws.ssm_prefix == "custom/prod"
    assert cfg.aws.function_name == "custom-fn"
    assert cfg.aws.ecr_repo_name == "custom-repo"
    assert cfg.aws.bucket_prefix == "customstack"
    assert cfg.branch_protection.repo == "org/repo"
    assert cfg.branch_protection.branch == "release"
    assert cfg.branch_protection.required_checks == ("CI Gate", "Migration Gate")

    f_warn = Finding(check="limits", message="near limit", path="a.py", severity="warning")
    assert f_warn.format_text() == "[WARN] (limits) a.py: near limit"
    f_global = Finding(check="graph", message="missing")
    assert f_global.format_text() == "[ERROR] (graph) missing"
    f_line = Finding(check="sec", message="leak", path="b.py", line=7)
    assert f_line.format_text() == "[ERROR] (sec) b.py:7: leak"
    assert CheckReport(name="empty").format_text() == "OK: empty (errors=0, warnings=0)"


def test_cli_help_returns_zero(capsys: CaptureFixture[str]) -> None:
    """Running CLI with no subcommand prints help and returns 0."""
    assert main([]) == 0
    assert "platform-ci" in capsys.readouterr().out


@given(
    checks=st.lists(
        st.tuples(
            st.text(min_size=1, max_size=12, alphabet=st.characters(whitelist_categories=("L", "N"))),
            st.text(min_size=1, max_size=30),
            st.sampled_from(["error", "warning"]),
        ),
        max_size=10,
    ),
    strict_warnings=st.booleans(),
)
def test_check_report_invariants(
    checks: list[tuple[str, str, str]], strict_warnings: bool
) -> None:
    """CheckReport counts and pass/fail state remain consistent across findings."""
    findings = tuple(
        Finding(
            check=c,
            message=m,
            path="src/mod.py",
            line=10,
            severity="warning" if s == "warning" else "error",
        )
        for c, m, s in checks
    )
    report = CheckReport(name="test", findings=findings, strict_warnings=strict_warnings)
    expected_errors = sum(1 for f in findings if f.severity == "error")
    expected_warnings = sum(1 for f in findings if f.severity == "warning")
    assert report.error_count == expected_errors
    assert report.warning_count == expected_warnings
    assert report.passed == (expected_errors == 0 and (not strict_warnings or expected_warnings == 0))
    parsed = json.loads(report.to_json())
    assert parsed["error_count"] == expected_errors
    assert parsed["warning_count"] == expected_warnings
    assert len(parsed["findings"]) == len(findings)
    assert ("OK:" if report.passed else "FAIL:") in report.format_text()


@given(num=st.integers(min_value=1, max_value=9999))
def test_normalize_id_roundtrip(num: int) -> None:
    """normalize_id pads numeric IDs to 4 digits deterministically."""
    expected = f"TASK-{str(num).zfill(4)}"
    assert normalize_id("TASK", str(num)) == expected
    assert normalize_id("task", f"task-{num}") == expected


def test_parse_frontmatter_and_as_str_list() -> None:
    """parse_frontmatter handles scalars, inline lists, block lists, comments, and invalid blocks."""
    doc = (
        "---\n"
        "# comment line\n"
        "\n"
        "id: '0001'\n"
        "invalid_no_colon\n"
        "tags: [a, b]\n"
        "items:\n"
        "  - one\n"
        "  - two\n"
        "---\n"
        "# Body\n"
    )
    fm = parse_frontmatter(doc)
    assert fm["id"] == "0001"
    assert fm["tags"] == ["a", "b"]
    assert fm["items"] == ["one", "two"]
    assert as_str_list(fm["items"]) == ["one", "two"]
    assert as_str_list("single") == ["single"]
    assert as_str_list(None) == []
    assert as_str_list(["", " x "]) == ["x"]
    assert parse_frontmatter("no frontmatter") == {}
    assert parse_frontmatter("---\nunclosed: true\n") == {}
    assert parse_frontmatter("---\n- orphan\nkey: 'val'\n---\n") == {"key": "val"}
    assert parse_frontmatter("---\nempty_list:\nnext: \"quoted\"\n---\n") == {
        "empty_list": [],
        "next": "quoted",
    }
    assert parse_frontmatter("---\na: 1\n---\nBody\n---\nMore\n") == {"a": "1"}
    assert normalize_id("TASK", "") == ""
    assert normalize_id("TASK", "custom-abc") == "CUSTOM-ABC"


def test_non_int_limits_and_non_dict_allowed_deps(tmp_path: Path) -> None:
    """Non-int max_lines/warn_lines and non-dict allowed_bc_deps fall back to defaults."""
    (tmp_path / "pyproject.toml").write_text(
        """
[tool.platform_ci.invariants]
max_lines = "not_an_int"
warn_lines = "not_an_int"
allowed_bc_deps = "invalid"
source_roots = ["", "  ", "src"]
""".strip(),
        encoding="utf-8",
    )
    cfg = PlatformCiConfig.from_pyproject(tmp_path)
    assert cfg.invariants.max_lines == 499
    assert cfg.invariants.warn_lines == 400
    assert cfg.invariants.allowed_bc_deps == ()
    assert cfg.invariants.source_roots == ("src",)
    assert cfg.invariants.deps_for("core") is None
    (tmp_path / "pyproject.toml").write_text("[tool.platform_ci.invariants]\n", encoding="utf-8")
    empty_cfg = PlatformCiConfig.from_pyproject(tmp_path)
    assert empty_cfg == PlatformCiConfig()
