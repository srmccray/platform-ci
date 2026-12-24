"""Frontdoor BDD and Hypothesis property tests for platform_ci.invariants CLI and PMaC/security."""

from __future__ import annotations

import json
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.core import Finding, InvariantsConfig
from platform_ci.invariants import (
    check_artifact_ids,
    check_css_custom_properties,
    check_markdown_links,
    check_registries_and_priority,
    check_secrets,
)

scenarios("features/invariants_cli.feature")


def _write_clean_repo(root: Path) -> None:
    (root / "docs" / "project" / "adrs" / "accepted").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "project" / "product" / "accepted").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "project" / "user_stories" / "accepted").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "project" / "backlog" / "refined").mkdir(parents=True, exist_ok=True)
    (root / "web" / "src" / "styles").mkdir(parents=True, exist_ok=True)
    (root / "src").mkdir(parents=True, exist_ok=True)

    (root / "docs" / "project" / "adrs" / "REGISTRY.md").write_text("| ADR-0001 |\n", encoding="utf-8")
    (root / "docs" / "project" / "adrs" / "accepted" / "adr-0001-init.md").write_text(
        "---\nid: '0001'\n---\n# ADR-0001\n", encoding="utf-8"
    )
    (root / "docs" / "project" / "product" / "REGISTRY.md").write_text("| PRD-0001 |\n", encoding="utf-8")
    (root / "docs" / "project" / "product" / "accepted" / "prd-0001-core.md").write_text(
        "---\nid: '0001'\n---\n# PRD-0001\n", encoding="utf-8"
    )
    (root / "docs" / "project" / "user_stories" / "REGISTRY.md").write_text("| US-0001 |\n", encoding="utf-8")
    (root / "docs" / "project" / "user_stories" / "accepted" / "us-0001-init.md").write_text(
        "---\nid: '0001'\n---\n# US-0001\n", encoding="utf-8"
    )
    (root / "docs" / "project" / "backlog" / "PRIORITY.md").write_text(
        "- **TASK-0001 (Refined)**: [`0001-init`](refined/0001-init.md)\n", encoding="utf-8"
    )
    (root / "docs" / "project" / "backlog" / "refined" / "0001-init.md").write_text(
        "---\nid: '0001'\n---\n# TASK-0001\n", encoding="utf-8"
    )
    (root / "docs" / "index.md").write_text("[ADR](project/adrs/REGISTRY.md)\n", encoding="utf-8")
    (root / "web" / "src" / "styles" / "tokens.css").write_text(
        ":root { --accent: #fff; }\nbody { color: var(--accent); }\n", encoding="utf-8"
    )
    (root / "src" / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")


@bdd_given(
    "a repository with broken Markdown links, undefined CSS var(--token), unindexed PRIORITY.md tasks, or leaked secret patterns",
    target_fixture="inv_repo",
)
def given_broken_inv_repo(tmp_path: Path) -> Path:
    _write_clean_repo(tmp_path)
    (tmp_path / "docs" / "index.md").write_text("[Missing](does-not-exist.md)\n", encoding="utf-8")
    (tmp_path / "web" / "src" / "styles" / "tokens.css").write_text(
        "body { color: var(--missing-token); }\n", encoding="utf-8"
    )
    (tmp_path / "docs" / "project" / "backlog" / "refined" / "0002-extra.md").write_text(
        "---\nid: '0002'\n---\n# TASK-0002\n", encoding="utf-8"
    )
    fake_aws = "AKIA" + ("B" * 16)
    (tmp_path / "src" / "leak.py").write_text(f'KEY = "{fake_aws}"\n', encoding="utf-8")
    return tmp_path


@when("Robin runs `uv run platform-ci invariants --all`", target_fixture="inv_cli_result")
def when_run_invariants_cli(
    inv_repo: Path, capsys: CaptureFixture[str]
) -> tuple[int, str, Path]:
    code = main(["invariants", "--repo-root", str(inv_repo), "--all", "--json"])
    out = capsys.readouterr().out
    return code, out, inv_repo


@then("the CLI exits 1 reporting every violation and exits 0 once all issues are resolved")
def then_invariants_cli_reports_and_recovers(
    inv_cli_result: tuple[int, str, Path], capsys: CaptureFixture[str]
) -> None:
    code, out, repo = inv_cli_result
    assert code == 1
    payload = json.loads(out)
    assert payload["passed"] is False
    checks = {item["check"] for item in payload["findings"]}
    assert {"links", "css", "registries", "secrets"} <= checks

    _write_clean_repo(repo)
    (repo / "docs" / "project" / "backlog" / "refined" / "0002-extra.md").unlink()
    (repo / "src" / "leak.py").unlink()
    assert main(["invariants", "--repo-root", str(repo), "--all"]) == 0
    assert "OK: invariants" in capsys.readouterr().out


def test_dogfood_platform_ci_invariants_all(capsys: CaptureFixture[str]) -> None:
    """Running `platform-ci invariants --all` on platform-ci itself exits 0."""
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    code = main(["invariants", "--repo-root", str(repo_root), "--all"])
    assert code == 0
    assert "OK: invariants" in capsys.readouterr().out


def test_exact_pmac_links_css_and_secret_findings(tmp_path: Path, capsys: CaptureFixture[str]) -> None:
    """Verify exact Finding fields for duplicate IDs, missing registry, links, CSS, and secrets."""
    _write_clean_repo(tmp_path)
    (tmp_path / "docs" / "project" / "adrs" / "accepted" / "adr-0002-dup.md").write_text(
        "---\nid: '0001'\n---\n# ADR-0002\n", encoding="utf-8"
    )
    (tmp_path / "docs" / "project" / "backlog" / "PRIORITY.md").write_text(
        "- **TASK-0099 (Refined)**: [`0099-ghost`](refined/0099-ghost.md)\n", encoding="utf-8"
    )
    assert check_artifact_ids(tmp_path) == [
        Finding(
            check="artifact-ids",
            severity="error",
            path="docs/project/adrs/accepted/adr-0001-init.md",
            message=(
                "Duplicate ID 0001 in adrs: "
                "['docs/project/adrs/accepted/adr-0001-init.md', "
                "'docs/project/adrs/accepted/adr-0002-dup.md']"
            ),
        )
    ]
    assert check_registries_and_priority(tmp_path) == [
        Finding(
            check="registries",
            severity="error",
            path="docs/project/adrs/accepted/adr-0002-dup.md",
            message="Missing ADR-0002 in adrs/REGISTRY.md",
        ),
        Finding(
            check="registries",
            severity="error",
            path="docs/project/backlog/PRIORITY.md",
            message="Unindexed task in PRIORITY.md: TASK-0001",
        ),
        Finding(
            check="registries",
            severity="error",
            path="docs/project/backlog/PRIORITY.md",
            message="Missing task file for PRIORITY.md: TASK-0099",
        ),
    ]

    # Fenced code blocks & external links are ignored; real broken relative links report line numbers
    (tmp_path / "docs" / "guide.md").write_text(
        "```markdown\n[ignored](missing.md)\n```\n[ext](https://example.com)\n[bad](nope.md#sec)\n",
        encoding="utf-8",
    )
    assert check_markdown_links(tmp_path) == [
        Finding(
            check="links",
            severity="error",
            path="docs/guide.md",
            line=5,
            message="Broken relative link: nope.md#sec",
        ),
        Finding(
            check="links",
            severity="error",
            path="docs/project/backlog/PRIORITY.md",
            line=1,
            message="Broken relative link: refined/0099-ghost.md",
        ),
    ]

    # CSS comments stripped; undefined token on line 2 detected
    (tmp_path / "web" / "src" / "styles" / "tokens.css").write_text(
        "/* var(--ignored) */\n.btn { bg: var(--missing); }\n", encoding="utf-8"
    )
    assert check_css_custom_properties(tmp_path) == [
        Finding(
            check="css",
            severity="error",
            path="web/src/styles/tokens.css",
            line=2,
            message="Undefined CSS custom property '--missing'",
        )
    ]

    # Secret scanner ignores uv.lock and detects ghp_ / private key headers
    (tmp_path / "src" / "uv.lock").write_text("ghp_" + ("x" * 36), encoding="utf-8")
    fake_ghp = "ghp_" + ("z" * 36)
    fake_pem = "-----BEGIN " + "PRIVATE KEY-----"
    (tmp_path / "src" / "creds.py").write_text(f"{fake_ghp}\n{fake_pem}\n", encoding="utf-8")
    assert check_secrets(tmp_path, InvariantsConfig(source_roots=("src",))) == [
        Finding(
            check="secrets",
            severity="error",
            path="src/creds.py",
            line=1,
            message="Secret pattern matched (github-pat)",
        ),
        Finding(
            check="secrets",
            severity="error",
            path="src/creds.py",
            line=2,
            message="Secret pattern matched (private-key)",
        ),
    ]

    # Selective flag & strict-warnings
    assert main(["invariants", "--repo-root", str(tmp_path), "--ids"]) == 1
    assert "FAIL: invariants" in capsys.readouterr().err

    for flag in ("--file-limits", "--ddd", "--dag", "--registries", "--links", "--css", "--secrets"):
        main(["invariants", "--repo-root", str(tmp_path), flag])
        capsys.readouterr()

    # strict_warnings=True turns a 400-line warning into failure
    (tmp_path / "src" / "warn_only.py").write_text("x = 1\n" * 410, encoding="utf-8")
    assert main(["invariants", "--repo-root", str(tmp_path), "--file-limits"]) == 0
    capsys.readouterr()
    assert main(["invariants", "--repo-root", str(tmp_path), "--file-limits", "--strict-warnings"]) == 1
    capsys.readouterr()

    # pyproject.toml [tool.platform_ci.invariants] overrides respected by run_all_invariants
    (tmp_path / "pyproject.toml").write_text(
        '[tool.platform_ci.invariants]\nsource_roots = ["src"]\nmax_lines = 5\n',
        encoding="utf-8",
    )
    assert main(["invariants", "--repo-root", str(tmp_path), "--file-limits"]) == 1
    assert ">5" in capsys.readouterr().err

    # Unregistered PRD in idea/ and US in accepted/
    (tmp_path / "docs" / "project" / "product" / "idea").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "project" / "product" / "idea" / "prd-0099-new.md").write_text(
        "---\nid: '0099'\n---\n# PRD\n", encoding="utf-8"
    )
    (tmp_path / "docs" / "project" / "user_stories" / "accepted" / "us-0099-new.md").write_text(
        "---\nid: '0099'\n---\n# US\n", encoding="utf-8"
    )
    reg_msgs = [f.message for f in check_registries_and_priority(tmp_path)]
    assert "Missing PRD-0099 in product/REGISTRY.md" in reg_msgs
    assert "Missing US-0099 in user_stories/REGISTRY.md" in reg_msgs


@settings(max_examples=25)
@given(suffix=st.text(min_size=36, max_size=36, alphabet="abcdef"))
def test_secret_scanner_detects_generated_pat(suffix: str) -> None:
    """Secret scanner detects any 36-char alphanumeric ghp_ token."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "src").mkdir()
        (root / "src" / "tok.py").write_text(f'TOKEN = "ghp_{suffix}"\n', encoding="utf-8")
        findings = check_secrets(root, InvariantsConfig(source_roots=("src",)))
        assert len(findings) == 1 and findings[0].check == "secrets"
