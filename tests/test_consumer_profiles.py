"""Blackbox, BDD, and Hypothesis parity tests for consumer profiles (movie-ranking-v2)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.aws_preflight import default_action_resources
from platform_ci.cli.main import main
from platform_ci.core import AwsPreflightConfig
from platform_ci.specops_guard import evaluate_active_task_gate

_SHA_A = "a" * 40
_SHA_B = "b" * 40


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


@scenario(
    "features/consumer_profiles.feature",
    "Hardened platform-ci CLI passes full movie-ranking-v2 consumer profile parity checks",
)
def test_consumer_profile_parity_bdd() -> None:
    """Execute BDD scenario for movie-ranking-v2 consumer parity."""


@bdd_given(
    "a repository configured with the movie-ranking-v2 [tool.platform_ci] profile "
    "and concrete AWS deploy role ARNs",
    target_fixture="ctx",
)
def given_movie_ranking_consumer_repo(tmp_path: Path) -> dict[str, object]:
    repo = tmp_path / "movie-ranking-v2"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")

    _write(
        repo / "pyproject.toml",
        '[project]\nname = "movie-ranking"\nversion = "2.0.0"\ndependencies = []\n'
        '[dependency-groups]\ndev = ["platform-ci"]\n'
        '[tool.uv.sources]\n'
        f'platform-ci = {{ git = "https://github.com/srmccray/platform-ci.git", rev = "{_SHA_A}" }}\n'
        '[tool.platform_ci.invariants]\n'
        'source_roots = ["src", "tests", "web", "infra"]\n'
        'grandfathered = ["web/src/api/schema.generated.ts"]\n'
        'bc_names = ["core", "composition", "catalog", "library", "analytics", "imports"]\n'
        'css_styles_dir = "web/src/styles"\n'
        '[tool.platform_ci.invariants.allowed_bc_deps]\n'
        'core = []\n'
        'catalog = ["core"]\n'
        'library = ["core", "catalog"]\n'
        'composition = ["core", "catalog", "library"]\n'
        '[tool.platform_ci.supply_chain]\n'
        'node_dirs = ["infra", "web"]\n'
        'cdn_html_globs = ["web/index.html"]\n'
        'git_sha_packages = ["platform-ci"]\n'
        '[tool.platform_ci.aws]\n'
        'stack_prefix = "MovieRankingV2Stack"\n'
        'ssm_prefix = "movie-ranking-v2/prod"\n'
        'function_name = "movie-ranking-v2-api"\n'
        'ecr_repo_name = "movie-ranking-v2-api"\n'
        'bucket_prefix = "movierankingv2stack"\n',
    )
    _write(repo / "uv.lock", f'[[package]]\nname = "platform-ci"\nsource = {{ git = "https://github.com/srmccray/platform-ci.git?rev={_SHA_A}#{_SHA_A}" }}\n')
    _write(repo / "src/core/domain.py", "X = 1\n")
    _write(repo / "src/composition/app.py", "from core import domain\n")
    _write(repo / "web/index.html", "<!doctype html><html><body>OK</body></html>\n")
    _write(repo / "web/src/styles/tokens.css", ":root { --accent: #fff; }\n")
    _write(repo / "web/src/api/schema.generated.ts", "// line\n" * 510)
    for d in ("infra", "web"):
        _write(repo / f"{d}/package.json", '{"name": "pkg", "dependencies": {"react": "19.0.0"}}\n')
        _write(repo / f"{d}/package-lock.json", "{}\n")
        _write(repo / f"{d}/.npmrc", "ignore-scripts=true\nsave-exact=true\npackage-lock=true\n")
    _write(
        repo / ".github/workflows/ci.yml",
        f"name: CI\non: push\njobs:\n  ci:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: srmccray/platform-ci/actions/setup-toolchain@{_SHA_A}\n",
    )
    _write(repo / "docs/index.md", "# Docs\n")
    _write(repo / "docs/project/user_stories/PERSONAS.md", "## 1. Robin — Reviewer\n")
    _write(repo / "docs/project/adrs/accepted/adr-0001-spec.md", "# ADR-0001: Spec\n")
    _write(repo / "docs/project/adrs/REGISTRY.md", "ADR-0001\n")
    _write(
        repo / "docs/project/product/accepted/prd-0001-p.md",
        "---\nid: '0001'\ntarget_persona: Robin\n---\n- [US-0001](../../user_stories/accepted/us-0001-s.md)\n- [TASK-0001](../../backlog/refined/0001-t.md)\n",
    )
    _write(repo / "docs/project/product/REGISTRY.md", "PRD-0001\n")
    _write(
        repo / "docs/project/user_stories/accepted/us-0001-s.md",
        "---\nid: '0001'\npersona: Robin\ngoverning_prd: PRD-0001\n---\n```gherkin\nScenario: S\n  Given a\n  When b\n  Then c\n```\n",
    )
    _write(repo / "docs/project/user_stories/REGISTRY.md", "US-0001\n")
    _write(
        repo / "docs/project/backlog/refined/0001-t.md",
        "---\nid: '0001'\nstatus: Refined\ngoverning_adrs: [ADR-0001]\ngoverning_prds: [PRD-0001]\ngoverning_stories: [US-0001]\n---\n",
    )
    _write(repo / "docs/project/backlog/PRIORITY.md", "- TASK-0001\n")
    _write(repo / "docs/project/backlog/ROADMAP.md", "# Roadmap\n")

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return {"repo": repo, "tmp_path": tmp_path}


@when("Dev runs invariants, supply-chain, specops-guard, aws-preflight, lambda-smoke, build-docs, and hooks install")
def when_run_consumer_suite(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo = ctx["repo"]
    tmp_path = ctx["tmp_path"]
    assert isinstance(repo, Path) and isinstance(tmp_path, Path)

    ctx["inv_rc"] = main(["invariants", "--all", "--repo-root", str(repo)])
    ctx["sup_rc"] = main(["supply-chain", "--repo-root", str(repo)])
    ctx["graph_rc"] = main(["specops-guard", "--check-graph", "--repo-root", str(repo)])
    ctx["hooks_rc"] = main(["hooks", "install", "--repo", str(repo)])
    ctx["hooks_chk"] = main(["hooks", "install", "--repo", str(repo), "--check"])

    # Staged docs-only commit message passes --verify-commit-msg without SpecOps-Task trailer
    _write(repo / "docs/guide.md", "# Guide\n")
    _git(repo, "add", "docs/guide.md")
    msg_file = tmp_path / "MSG"
    msg_file.write_text("docs: update guide\n", encoding="utf-8")
    ctx["docs_msg_rc"] = main(
        ["specops-guard", "--repo-root", str(repo), "--verify-commit-msg", str(msg_file)]
    )

    # Workflow SHA drift fails supply-chain
    _write(
        repo / ".github/workflows/ci.yml",
        f"name: CI\non: push\njobs:\n  ci:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: srmccray/platform-ci/actions/setup-toolchain@{_SHA_B}\n",
    )
    ctx["drift_rc"] = main(["supply-chain", "--repo-root", str(repo)])

    # docs_builder renders Project Specs nav + frontmatter/heading titles
    out_site = tmp_path / "site"
    ctx["docs_rc"] = main(["build-docs", "--docs-dir", str(repo / "docs"), "--out", str(out_site)])
    ctx["site_index"] = (out_site / "index.html").read_text(encoding="utf-8")

    # lambda-smoke --default-test-env + --env sets env vars
    mod = tmp_path / "env_lambda.py"
    mod.write_text(
        "import json, os\n"
        "def handler(e, c):\n"
        "    ok = os.environ.get('APP_ENV') == 'test' and os.environ.get('CUSTOM_VAR') == '1'\n"
        "    return {'statusCode': 200 if ok else 500, 'body': json.dumps({'status': 'ok'})}\n",
        encoding="utf-8",
    )
    import sys

    sys.path.insert(0, str(tmp_path))
    old_app_env = os.environ.get("APP_ENV")
    os.environ["APP_ENV"] = "production"
    try:
        ctx["lam_rc"] = main(
            [
                "lambda-smoke",
                "--handler-module",
                "env_lambda:handler",
                "--default-test-env",
                "--env",
                "CUSTOM_VAR=1",
            ]
        )
        assert os.environ.get("APP_ENV") == "production"
    finally:
        sys.path.remove(str(tmp_path))
        os.environ.pop("CUSTOM_VAR", None)
        if old_app_env is not None:
            os.environ["APP_ENV"] = old_app_env
        else:
            os.environ.pop("APP_ENV", None)
    capsys.readouterr()


@then("all checks exit 0 and detect any workflow SHA drift or non-Refined task trailer")
def then_verify_consumer_suite(ctx: dict[str, object]) -> None:
    assert ctx["inv_rc"] == 0
    assert ctx["sup_rc"] == 0
    assert ctx["graph_rc"] == 0
    assert ctx["hooks_rc"] == 0
    assert ctx["hooks_chk"] == 0
    assert ctx["docs_msg_rc"] == 0
    assert ctx["drift_rc"] == 1
    assert ctx["docs_rc"] == 0
    assert ctx["lam_rc"] == 0
    site_index = str(ctx["site_index"])
    assert "<h2>Project Specs</h2>" in site_index
    assert "project/backlog/PRIORITY.html" in site_index


@settings(max_examples=25)
@given(num=st.integers(min_value=2, max_value=99))
def test_mixed_refined_and_non_refined_trailers_rejected(num: int) -> None:
    repo_root = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
    findings = evaluate_active_task_gate(
        repo_root,
        changed_files=["src/x.py"],
        commit_messages=[f"feat: x\n\nSpecOps-Task: TASK-0015\nSpecOps-Task: TASK-99{num}"],
    )
    assert len(findings) == 1
    assert "do not reference an active Refined task" in findings[0].message

    cfg = AwsPreflightConfig(
        stack_prefix="MovieRankingV2Stack",
        ssm_prefix="movie-ranking-v2/prod",
        function_name="movie-ranking-v2-api",
        ecr_repo_name="movie-ranking-v2-api",
        bucket_prefix="movierankingv2stack",
    )
    res = default_action_resources("arn:aws:iam::111122223333:role/deploy", cfg)
    assert res["ecr:SetRepositoryPolicy"] == (
        "arn:aws:ecr:us-east-1:111122223333:repository/movie-ranking-v2-api",
    )


@scenario(
    "features/consumer_profiles.feature",
    "Hardened platform-ci CLI passes identity-service UV-workspace, virtual-link, and shell-hook checks",
)
def test_identity_service_consumer_profile_bdd() -> None:
    """Execute BDD scenario for identity-service consumer parity."""


@bdd_given(
    "a repository configured with the identity-service [tool.platform_ci] profile "
    "and local workspace Dockerfile",
    target_fixture="id_ctx",
)
def given_identity_service_repo(tmp_path: Path) -> dict[str, object]:
    repo = tmp_path / "identity-service"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")

    _write(
        repo / "pyproject.toml",
        '[project]\nname = "identity-service"\nversion = "0.1.0"\ndependencies = []\n'
        '[dependency-groups]\ndev = ["platform-ci"]\n'
        '[tool.uv.sources]\nidentity-client = { workspace = true }\n'
        f'platform-ci = {{ git = "https://github.com/srmccray/platform-ci.git", rev = "{_SHA_A}" }}\n'
        '[tool.platform_ci.invariants]\n'
        'source_roots = ["src", "packages", "portal", "infra", "scripts"]\n'
        'bc_names = ["core", "composition", "identity", "authn"]\n'
        'css_styles_dir = "portal/assets"\n'
        '[tool.platform_ci.invariants.allowed_bc_deps]\n'
        'core = []\nidentity = ["core"]\nauthn = ["core", "identity"]\n'
        'composition = ["core", "identity", "authn"]\n'
        '[tool.platform_ci.supply_chain]\nnode_dirs = ["infra"]\n'
        'cdn_html_globs = ["portal/**/*.html"]\ngit_sha_packages = ["platform-ci"]\n'
        '[tool.platform_ci.specops_guard]\nrequire_prs_on_complete = false\n'
        '[tool.platform_ci.aws]\nstack_prefix = "IdentityServiceStack"\n'
        'ssm_prefix = "/identity-service/prod"\nfunction_name = "identity-service-api-img"\n'
        'ecr_repo_name = "identity-service-api"\nbucket_name = "live-portal-bucket"\n'
        'distribution_id = "ELIVE123"\n',
    )
    _write(
        repo / "uv.lock",
        f'[[package]]\nname = "platform-ci"\nsource = {{ git = "https://github.com/srmccray/platform-ci.git?rev={_SHA_A}#{_SHA_A}" }}\n',
    )
    digest = "0" * 64
    _write(
        repo / "Dockerfile",
        f"FROM public.ecr.aws/lambda/python:3.13@sha256:{digest} AS builder\n"
        "RUN uv pip install --python /var/lang/bin/python3 --target /opt/deps --require-hashes -r req.txt \\\n"
        "    && uv pip install --python /var/lang/bin/python3 --target /opt/deps --no-deps ./packages/identity-client\n\n"
        f"FROM public.ecr.aws/lambda/python:3.13@sha256:{digest}\n"
        "COPY --from=builder /opt/deps /var/task\n",
    )
    _write(repo / "src/core/models.py", "X = 1\n")
    _write(repo / "src/composition/app.py", "from core import models\n")
    _write(repo / "portal/index.html", "<!doctype html><html><body>Portal</body></html>\n")
    _write(repo / "portal/assets/styles.css", ":root { --bg: #000; }\n")
    _write(repo / "infra/package.json", '{"name": "infra", "dependencies": {"aws-cdk-lib": "2.279.0"}}\n')
    _write(repo / "infra/package-lock.json", "{}\n")
    _write(repo / "infra/.npmrc", "ignore-scripts=true\nsave-exact=true\npackage-lock=true\n")
    _write(
        repo / ".github/workflows/ci.yml",
        f"name: CI\non: push\njobs:\n  ci:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: srmccray/platform-ci/actions/setup-toolchain@{_SHA_A}\n",
    )
    _write(repo / "docs/index.md", "See [Map](visualizer/?focus=authn#tab=canvas) and [API](openapi.json).\n")
    _write(repo / "docs/project/user_stories/PERSONAS.md", "## 1. Elena — User\n## 2. Priya — Architect\n")
    _write(repo / "docs/project/adrs/accepted/adr-0001-x.md", "# ADR-0001: X\n")
    _write(repo / "docs/project/adrs/REGISTRY.md", "ADR-0001\n")
    _write(
        repo / "docs/project/product/shipped/prd-0001-p.md",
        "---\nid: '0001'\ntarget_persona: \"Elena, Priya\"\n---\n- US-0001\n- TASK-0001\n",
    )
    _write(repo / "docs/project/product/REGISTRY.md", "PRD-0001\n")
    _write(
        repo / "docs/project/user_stories/accepted/us-0001-s.md",
        "---\nid: '0001'\npersona: Elena\ngoverning_prd: PRD-0001\n---\n```gherkin\nScenario: S\n  Given a\n  When b\n  Then c\n```\n",
    )
    _write(repo / "docs/project/user_stories/REGISTRY.md", "US-0001\n")
    _write(
        repo / "docs/project/backlog/complete/0001-t.md",
        "---\nid: '0001'\nstatus: Complete\ngoverning_adrs: [ADR-0001]\ngoverning_prds: [PRD-0001]\ngoverning_stories: [US-0001]\n---\n",
    )
    _write(repo / "docs/project/backlog/PRIORITY.md", "- TASK-0001\n")
    _write(repo / "docs/project/backlog/ROADMAP.md", "# Roadmap\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return {"repo": repo}


@when("Dev runs invariants, supply-chain, specops-guard, aws-preflight, and pre-commit shell syntax checks")
def when_run_identity_suite(id_ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    repo = id_ctx["repo"]
    assert isinstance(repo, Path)
    id_ctx["inv_rc"] = main(["invariants", "--all", "--repo-root", str(repo)])
    id_ctx["sup_rc"] = main(["supply-chain", "--repo-root", str(repo)])
    id_ctx["graph_rc"] = main(["specops-guard", "--check-graph", "--repo-root", str(repo)])
    id_ctx["hooks_rc"] = main(["hooks", "install", "--repo", str(repo)])

    bad_sh = repo / "scripts" / "broken.sh"
    _write(bad_sh, "#!/usr/bin/env bash\nif true; then\n  echo oops\n")
    _git(repo, "add", "scripts/broken.sh")
    hook_proc = subprocess.run(
        [str(repo / ".git" / "hooks" / "pre-commit")],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    id_ctx["hook_rc"] = hook_proc.returncode
    id_ctx["hook_err"] = hook_proc.stderr

    _write(
        repo / "Dockerfile",
        f"FROM public.ecr.aws/lambda/python:3.13@sha256:{'0' * 64}\n"
        "RUN uv pip install --no-deps httpx\n",
    )
    id_ctx["bad_df_rc"] = main(["supply-chain", "--repo-root", str(repo)])
    capsys.readouterr()


@then("identity-service checks exit 0 and reject un-hashed PyPI installs or invalid shell syntax")
def then_verify_identity_suite(id_ctx: dict[str, object]) -> None:
    assert id_ctx["inv_rc"] == 0
    assert id_ctx["sup_rc"] == 0
    assert id_ctx["graph_rc"] == 0
    assert id_ctx["hooks_rc"] == 0
    assert id_ctx["hook_rc"] != 0
    assert "Shell Syntax Violation" in str(id_ctx["hook_err"])
    assert id_ctx["bad_df_rc"] == 1

    cfg = AwsPreflightConfig(
        stack_prefix="IdentityServiceStack",
        ssm_prefix="/identity-service/prod",
        function_name="identity-service-api-img",
        ecr_repo_name="identity-service-api",
        bucket_name="live-portal-bucket",
        distribution_id="ELIVE123",
    )
    res = default_action_resources("arn:aws:iam::111122223333:role/deploy", cfg)
    assert res["s3:ListBucket"] == ("arn:aws:s3:::live-portal-bucket",)
    assert res["cloudfront:CreateInvalidation"] == (
        "arn:aws:cloudfront::111122223333:distribution/ELIVE123",
    )
