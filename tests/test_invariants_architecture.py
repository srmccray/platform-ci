"""Frontdoor BDD and Hypothesis property tests for platform_ci.invariants.architecture."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.core import Finding, InvariantsConfig
from platform_ci.invariants import (
    check_bounded_context_dag,
    check_ddd_purity,
    check_file_limits,
)

scenarios("features/invariants_architecture.feature")


@bdd_given(
    "a repository with a 505-line file, a domain.py importing sqlalchemy, and a core module importing a sibling BC",
    target_fixture="bad_repo",
)
def given_bad_repo(tmp_path: Path) -> Path:
    (tmp_path / "src" / "core").mkdir(parents=True)
    (tmp_path / "src" / "catalog").mkdir(parents=True)
    (tmp_path / "web" / "src" / "api").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text(
        '[tool.mutmut]\nonly_mutate = ["src/catalog/domain.py"]\n',
        encoding="utf-8",
    )
    (tmp_path / "src" / "core" / "big.py").write_text(
        "\n".join(["x = 1"] * 505) + "\n", encoding="utf-8"
    )
    (tmp_path / "src" / "core" / "bad_dep.py").write_text(
        "import catalog.domain\n", encoding="utf-8"
    )
    (tmp_path / "src" / "catalog" / "domain.py").write_text(
        "import sqlalchemy\n", encoding="utf-8"
    )
    (tmp_path / "web" / "src" / "api" / "schema.generated.ts").write_text(
        "\n".join(["export type X = string;"] * 600) + "\n", encoding="utf-8"
    )
    return tmp_path


@when("Robin runs the invariants domain checks", target_fixture="arch_findings")
def when_run_arch_checks(bad_repo: Path) -> list[Finding]:
    cfg = InvariantsConfig(
        source_roots=("src", "web"),
        grandfathered=("web/src/api/schema.generated.ts",),
        bc_names=("core", "catalog"),
        allowed_bc_deps=(("core", ()), ("catalog", ("core",))),
    )
    return [
        *check_file_limits(bad_repo, cfg),
        *check_ddd_purity(bad_repo, cfg),
        *check_bounded_context_dag(bad_repo, cfg),
    ]


@then("structured Finding objects are returned for each violation while grandfathered files are skipped")
def then_arch_findings_reported(arch_findings: list[Finding]) -> None:
    paths = {f.path for f in arch_findings}
    checks = {f.check for f in arch_findings}
    assert "src/core/big.py" in paths
    assert "src/catalog/domain.py" in paths
    assert "src/core/bad_dep.py" in paths
    assert "web/src/api/schema.generated.ts" not in paths
    assert {"file-limits", "ddd-purity", "bc-dag"} <= checks


@settings(max_examples=25)
@given(line_count=st.integers(min_value=1, max_value=600))
def test_file_limits_threshold_property(line_count: int) -> None:
    """File limits emit error >499, warning in 400..499, and nothing <400."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "src").mkdir()
        (root / "src" / "sample.py").write_text(
            "\n".join(["pass"] * line_count) + "\n", encoding="utf-8"
        )
        findings = check_file_limits(root, InvariantsConfig(source_roots=("src",)))
        if line_count > 499:
            assert len(findings) == 1 and findings[0].severity == "error"
        elif line_count >= 400:
            assert len(findings) == 1 and findings[0].severity == "warning"
        else:
            assert findings == []


def test_ddd_purity_mutmut_sync_and_missing_extra(tmp_path: Path) -> None:
    """DDD purity flags domain.py missing from only_mutate and missing extra modules."""
    (tmp_path / "src" / "billing").mkdir(parents=True)
    (tmp_path / "src" / "billing" / "domain.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "src" / "orders").mkdir(parents=True)
    (tmp_path / "src" / "orders" / "domain.py").write_text("from boto3 import client\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.mutmut]\nonly_mutate = ["src/orders/domain.py"]\n', encoding="utf-8"
    )
    cfg = InvariantsConfig(extra_domain_modules=("src/missing/domain.py",))
    findings = check_ddd_purity(tmp_path, cfg)
    assert findings == [
        Finding(
            check="ddd-purity",
            severity="error",
            path="src/billing/domain.py",
            message="Domain module missing from [tool.mutmut] only_mutate",
        ),
        Finding(
            check="ddd-purity",
            severity="error",
            path="src/missing/domain.py",
            message="Missing domain module",
        ),
        Finding(
            check="ddd-purity",
            severity="error",
            path="src/orders/domain.py",
            line=1,
            message="Forbidden domain import 'boto3'",
        ),
    ]


def test_dag_cycle_and_relative_imports(tmp_path: Path) -> None:
    """DAG checker detects cycles in config and illegal relative imports in package layout."""
    (tmp_path / "src" / "pkg" / "core").mkdir(parents=True)
    (tmp_path / "src" / "pkg" / "billing").mkdir(parents=True)
    (tmp_path / "src" / "pkg" / "core" / "service.py").write_text(
        "from ..billing import model\n", encoding="utf-8"
    )
    cyclic_cfg = InvariantsConfig(
        bc_names=("core", "billing"),
        allowed_bc_deps=(("core", ("billing",)), ("billing", ("core",))),
    )
    findings = check_bounded_context_dag(tmp_path, cyclic_cfg)
    assert findings == [
        Finding(
            check="bc-dag",
            severity="error",
            message="Bounded-context DAG configuration contains cycle: billing -> core -> billing",
        )
    ]

    default_cfg = InvariantsConfig(bc_names=("core", "billing"))
    rel_findings = check_bounded_context_dag(tmp_path, default_cfg)
    assert rel_findings == [
        Finding(
            check="bc-dag",
            severity="error",
            path="src/pkg/core/service.py",
            line=1,
            message="DAG violation: 'core' imports 'billing'",
        )
    ]


def test_file_limits_boundaries_ignore_dirs_and_empty_repo(tmp_path: Path) -> None:
    """Verify exact boundaries (399, 400, 499, 500), ignore_dirs, extensions, and defaults."""
    assert check_file_limits(tmp_path) == []
    assert check_ddd_purity(tmp_path) == []
    assert check_bounded_context_dag(tmp_path) == []

    (tmp_path / "src" / "node_modules").mkdir(parents=True)
    (tmp_path / "src" / "node_modules" / "ignored.py").write_text("x = 1\n" * 600, encoding="utf-8")
    (tmp_path / "src" / "notes.txt").write_text("x\n" * 600, encoding="utf-8")
    (tmp_path / "src" / "ok.py").write_text("x = 1\n" * 399, encoding="utf-8")
    (tmp_path / "src" / "warn_low.py").write_text("x = 1\n" * 400, encoding="utf-8")
    (tmp_path / "src" / "warn_high.py").write_text("x = 1\n" * 499, encoding="utf-8")
    (tmp_path / "src" / "hard.py").write_text("x = 1\n" * 500, encoding="utf-8")
    (tmp_path / "src" / "gen.ts").write_text("x = 1\n" * 600, encoding="utf-8")

    cfg = InvariantsConfig(grandfathered=("gen.ts",))
    findings = check_file_limits(tmp_path, cfg)
    by_path = {f.path: f for f in findings}
    assert set(by_path) == {"src/warn_low.py", "src/warn_high.py", "src/hard.py"}
    assert by_path["src/warn_low.py"].severity == "warning"
    assert ">=400" in by_path["src/warn_low.py"].message
    assert by_path["src/warn_high.py"].severity == "warning"
    assert by_path["src/hard.py"].severity == "error"
    assert ">499" in by_path["src/hard.py"].message


def test_ddd_purity_and_dag_edge_cases(tmp_path: Path) -> None:
    """Verify mutmut edge cases, line numbers, self-imports, and valid multi-hop DAGs."""
    (tmp_path / "src" / "core").mkdir(parents=True)
    (tmp_path / "src" / "catalog").mkdir(parents=True)
    (tmp_path / "src" / "misc").mkdir(parents=True)
    (tmp_path / "src" / "core" / "domain.py").write_text("x = 1\nimport httpx\n", encoding="utf-8")
    (tmp_path / "src" / "catalog" / "a.py").write_text("import catalog.b\n", encoding="utf-8")
    (tmp_path / "src" / "catalog" / "b.py").write_text("from core import x\n", encoding="utf-8")
    (tmp_path / "src" / "misc" / "other.py").write_text("import core\n", encoding="utf-8")

    # Empty only_mutate list -> no sync error, still checks AST
    (tmp_path / "pyproject.toml").write_text("[tool.mutmut]\nonly_mutate = []\n", encoding="utf-8")
    findings = check_ddd_purity(tmp_path)
    assert len(findings) == 1
    assert findings[0].line == 2
    assert findings[0].path == "src/core/domain.py"

    # Valid acyclic 3-node DAG + relative imports + package imports
    (tmp_path / "src" / "library").mkdir(parents=True)
    (tmp_path / "src" / "library" / "mod.py").write_text(
        "from . import helper\nimport catalog.a\n", encoding="utf-8"
    )
    (tmp_path / "src" / "core" / "rel.py").write_text(
        "from . import domain\nfrom ....outside import x\n", encoding="utf-8"
    )
    dag_cfg = InvariantsConfig(
        bc_names=("core", "catalog", "library"),
        allowed_bc_deps=(("core", ()), ("catalog", ("core",)), ("library", ("core", "catalog"))),
    )
    assert check_bounded_context_dag(tmp_path, dag_cfg) == []

    # Exact Finding equality on DDD purity & DAG violation (including dotted imports)
    (tmp_path / "pyproject.toml").write_text('[tool]\nmutmut = "bad"\n', encoding="utf-8")
    (tmp_path / "src" / "core" / "domain.py").write_text(
        "import sqlalchemy.orm\nfrom fastapi.responses import JSONResponse\n",
        encoding="utf-8",
    )
    assert check_ddd_purity(tmp_path) == [
        Finding(
            check="ddd-purity",
            severity="error",
            path="src/core/domain.py",
            line=1,
            message="Forbidden domain import 'sqlalchemy'",
        ),
        Finding(
            check="ddd-purity",
            severity="error",
            path="src/core/domain.py",
            line=2,
            message="Forbidden domain import 'fastapi'",
        ),
    ]

    (tmp_path / "src" / "core" / "bad_imp.py").write_text(
        "import catalog.a\n", encoding="utf-8"
    )
    dag_findings = check_bounded_context_dag(tmp_path, dag_cfg)
    assert dag_findings == [
        Finding(
            check="bc-dag",
            severity="error",
            path="src/core/bad_imp.py",
            line=1,
            message="DAG violation: 'core' imports 'catalog'",
        )
    ]
