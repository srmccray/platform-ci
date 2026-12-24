"""Frontdoor BDD and Hypothesis property tests for supply-chain CLI and Node/policy checks."""

from __future__ import annotations

import json
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.core import Finding, SupplyChainConfig
from platform_ci.supply_chain import (
    find_external_cdn_assets,
    find_git_sha_package_drift,
    find_unpinned_node_deps,
    find_unpinned_uvx_calls,
    is_exact_npm_version,
)

scenarios("features/supply_chain_cli.feature")

_SHA40 = "a" * 40
_SHA40_B = "b" * 40


def _write_clean_node_pkg(pkg_dir: Path) -> None:
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "package.json").write_text(
        json.dumps(
            {
                "dependencies": {
                    "aws-cdk-lib": "2.170.0",
                    "platform-cdk": f"git+https://github.com/srmccray/platform-cdk.git#{_SHA40}",
                }
            }
        ),
        encoding="utf-8",
    )
    (pkg_dir / "package-lock.json").write_text("{}\n", encoding="utf-8")
    (pkg_dir / ".npmrc").write_text(
        "ignore-scripts=true\nsave-exact=true\npackage-lock=true\n",
        encoding="utf-8",
    )


@bdd_given(
    "a repository with node_dirs containing git+https://...#<40-char-sha>, .npmrc guards, package-lock.json, and matching git_sha_packages SHAs",
    target_fixture="sc_cli_repo",
)
def given_clean_sc_cli_repo(tmp_path: Path) -> Path:
    _write_clean_node_pkg(tmp_path / "infra")
    (tmp_path / "web").mkdir(parents=True)
    (tmp_path / "web" / "index.html").write_text(
        '<script src="/assets/app.js"></script>\n', encoding="utf-8"
    )
    (tmp_path / "pyproject.toml").write_text(
        f'[tool.platform_ci.supply_chain]\nnode_dirs = ["infra"]\ngit_sha_packages = ["identity-client"]\n'
        f'[tool.uv.sources.identity-client]\ngit = "https://github.com/org/id.git"\nrev = "{_SHA40}"\n',
        encoding="utf-8",
    )
    (tmp_path / "uv.lock").write_text(
        f'[[package]]\nname = "identity-client"\nsource = {{ git = "https://github.com/org/id.git?rev={_SHA40}" }}\n',
        encoding="utf-8",
    )
    return tmp_path


@when("Robin runs `uv run platform-ci supply-chain`", target_fixture="sc_cli_run")
def when_run_sc_cli(sc_cli_repo: Path, capsys: CaptureFixture[str]) -> tuple[int, str, Path]:
    code = main(["supply-chain", "--repo-root", str(sc_cli_repo)])
    out = capsys.readouterr().out
    return code, out, sc_cli_repo


@then("the command exits 0, and exits 1 if any SHA drifts, bare uvx appears, or an external CDN tag is present")
def then_sc_cli_passes_then_fails(
    sc_cli_run: tuple[int, str, Path], capsys: CaptureFixture[str]
) -> None:
    code, out, repo = sc_cli_run
    assert code == 0
    assert "OK: supply-chain" in out

    (repo / "uv.lock").write_text(
        f'[[package]]\nname = "identity-client"\nsource = {{ git = "https://github.com/org/id.git?rev={_SHA40_B}" }}\n',
        encoding="utf-8",
    )
    (repo / "specops.toml").write_text("cmd = 'uvx ruff check'\n", encoding="utf-8")
    (repo / "web" / "index.html").write_text(
        '<script src="https://cdn.example.com/a.js"></script>\n', encoding="utf-8"
    )
    assert main(["supply-chain", "--repo-root", str(repo), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is False
    checks = {item["check"] for item in payload["findings"]}
    assert {"git-sha-sync", "no-uvx", "zero-cdn"} <= checks


def test_dogfood_platform_ci_supply_chain(capsys: CaptureFixture[str]) -> None:
    """Running `platform-ci supply-chain` on platform-ci itself exits 0."""
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    assert main(["supply-chain", "--repo-root", str(repo_root)]) == 0
    assert "OK: supply-chain" in capsys.readouterr().out


def test_root_node_dir_and_exact_findings(tmp_path: Path) -> None:
    """Verify root '.' node_dir (platform-cdk pattern) and exact Finding fields."""
    (tmp_path / "package.json").write_text(
        json.dumps({"devDependencies": {"cdk": "^2.170.0"}}), encoding="utf-8"
    )
    assert find_unpinned_node_deps(tmp_path, SupplyChainConfig(node_dirs=(".",))) == [
        Finding(
            check="node-pins",
            severity="error",
            path="package.json",
            message="Non-exact devDependencies pin 'cdk': '^2.170.0'",
        ),
        Finding(
            check="node-pins",
            severity="error",
            path="package-lock.json",
            message="Missing committed package-lock.json",
        ),
        Finding(
            check="node-pins",
            severity="error",
            path=".npmrc",
            message="Missing .npmrc script/pin guard file",
        ),
    ]

    (tmp_path / "package-lock.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / ".npmrc").write_text("ignore-scripts=true\n", encoding="utf-8")
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"a": "1.2.3"}}), encoding="utf-8"
    )
    assert find_unpinned_node_deps(tmp_path, SupplyChainConfig(node_dirs=(".",))) == [
        Finding(check="node-pins", severity="error", path=".npmrc", message="Missing 'save-exact=true' in .npmrc"),
        Finding(check="node-pins", severity="error", path=".npmrc", message="Missing 'package-lock=true' in .npmrc"),
    ]

    # Dockerfile + missing SHA check + hooks uvx + CDN link
    (tmp_path / "scripts" / "hooks").mkdir(parents=True)
    (tmp_path / "scripts" / "hooks" / "pre-commit").write_text(
        "# uvx ignored\nuvx ruff check\n", encoding="utf-8"
    )
    assert find_unpinned_uvx_calls(tmp_path) == [
        Finding(
            check="no-uvx",
            severity="error",
            path="scripts/hooks/pre-commit",
            line=2,
            message="Unpinned 'uvx' call is forbidden (use 'uv run')",
        )
    ]

    (tmp_path / "portal").mkdir()
    (tmp_path / "portal" / "index.html").write_text(
        '<link rel="stylesheet" href="https://cdn.example.com/a.css">\n'
        '<script src="https://cdn.example.com/b.js"></script>\n',
        encoding="utf-8",
    )
    assert find_external_cdn_assets(tmp_path) == [
        Finding(
            check="zero-cdn",
            severity="error",
            path="portal/index.html",
            line=1,
            message="External CDN <link> is forbidden",
        ),
        Finding(
            check="zero-cdn",
            severity="error",
            path="portal/index.html",
            line=2,
            message="External CDN <script> is forbidden",
        ),
    ]

    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    (tmp_path / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text(
        'RUN uv pip install "identity-client @ git+https://github.com/org/id.git@main"\n',
        encoding="utf-8",
    )
    assert find_git_sha_package_drift(
        tmp_path, SupplyChainConfig(git_sha_packages=("identity-client",))
    ) == [
        Finding(
            check="git-sha-sync",
            severity="error",
            path="pyproject.toml",
            message="identity-client missing 40-char git SHA in: pyproject.toml, uv.lock, Dockerfile",
        )
    ]

    (tmp_path / "pyproject.toml").write_text(
        f'[tool.uv.sources.identity-client]\nrev = "{_SHA40}"\n', encoding="utf-8"
    )
    (tmp_path / "uv.lock").write_text(
        f'[[package]]\nname = "identity-client"\nsource = {{ git = "https://github.com/org/id.git?rev={_SHA40}" }}\n',
        encoding="utf-8",
    )
    (tmp_path / "Dockerfile").write_text(
        f'RUN uv pip install "identity-client @ git+https://github.com/org/id.git@{_SHA40_B}"\n',
        encoding="utf-8",
    )
    drift_findings = find_git_sha_package_drift(
        tmp_path, SupplyChainConfig(git_sha_packages=("identity-client",))
    )
    assert len(drift_findings) == 1
    assert drift_findings[0].check == "git-sha-sync"
    assert "SHA drift detected" in drift_findings[0].message


@settings(max_examples=25)
@given(
    major=st.integers(min_value=0, max_value=99),
    minor=st.integers(min_value=0, max_value=99),
    patch=st.integers(min_value=0, max_value=99),
    hex40=st.text(min_size=40, max_size=40, alphabet="0123456789abcdef"),
)
def test_is_exact_npm_version_property(
    major: int, minor: int, patch: int, hex40: str
) -> None:
    """Exact semver and 40-char GitHub git+https SHAs pass; ranges and unpinned refs fail."""
    ver = f"{major}.{minor}.{patch}"
    assert is_exact_npm_version(ver) is True
    assert is_exact_npm_version(f"^{ver}") is False
    assert is_exact_npm_version(f"~{ver}") is False
    assert is_exact_npm_version(f"git+https://github.com/srmccray/platform-cdk.git#{hex40}") is True
    assert is_exact_npm_version("git+https://github.com/srmccray/platform-cdk.git#main") is False
    assert is_exact_npm_version("") is False
