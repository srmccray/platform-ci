"""Frontdoor BDD and Hypothesis property tests for Actions SHA and container digest checks."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.core import Finding
from platform_ci.supply_chain import (
    find_unpinned_docker_images,
    find_unpinned_github_actions,
    is_digest_pinned_image,
    is_sha_pinned_action,
    workflow_and_action_yaml_files,
)

scenarios("features/supply_chain_actions.feature")

_SHA40 = "a" * 40
_DIGEST64 = "b" * 64


@bdd_given(
    "a repository with a mutable Action tag in actions/ or .github/workflows/, a Dockerfile without @sha256:, or a --no-hashes wheel install",
    target_fixture="bad_sc_repo",
)
def given_bad_sc_repo(tmp_path: Path) -> Path:
    (tmp_path / "actions" / "setup").mkdir(parents=True)
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / "actions" / "setup" / "action.yml").write_text(
        "runs:\n  using: composite\n  steps:\n    - uses: actions/checkout@v7\n",
        encoding="utf-8",
    )
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(
        f"steps:\n  - uses: astral-sh/setup-uv@{_SHA40}\n    with:\n      version: latest\n",
        encoding="utf-8",
    )
    (tmp_path / "Dockerfile").write_text(
        "FROM python:3.13-slim\nRUN uv pip install --no-hashes -r req.txt\n",
        encoding="utf-8",
    )
    return tmp_path


@when("Robin runs the supply-chain Actions and container verifiers", target_fixture="sc_findings")
def when_run_sc_verifiers(bad_sc_repo: Path) -> list[Finding]:
    return [
        *find_unpinned_github_actions(bad_sc_repo),
        *find_unpinned_docker_images(bad_sc_repo),
    ]


@then("violations are reported with file paths and line numbers")
def then_sc_violations_reported(sc_findings: list[Finding]) -> None:
    assert sc_findings == [
        Finding(
            check="actions-sha",
            severity="error",
            path=".github/workflows/ci.yml",
            line=4,
            message="Floating version 'latest' is forbidden",
        ),
        Finding(
            check="actions-sha",
            severity="error",
            path="actions/setup/action.yml",
            line=4,
            message="Unpinned Action 'actions/checkout@v7' (need 40-char SHA)",
        ),
        Finding(
            check="container-digest",
            severity="error",
            path="Dockerfile",
            line=1,
            message="Unpinned base image 'python:3.13-slim'",
        ),
        Finding(
            check="wheel-hashes",
            severity="error",
            path="Dockerfile",
            message="'--no-hashes' is forbidden; keep wheel hashes",
        ),
        Finding(
            check="wheel-hashes",
            severity="error",
            path="Dockerfile",
            message="PyPI 'uv pip install' must pass '--require-hashes'",
        ),
    ]


def test_clean_and_additional_container_edges(tmp_path: Path) -> None:
    """Verify stage-aware COPY --from, git+https --no-deps, workflow/compose images, and comments."""
    (tmp_path / ".github" / "actions" / "local").mkdir(parents=True)
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "actions" / "local" / "action.yaml").write_text(
        "# - uses: ignored@v1\n- uses: ./actions/setup\n",
        encoding="utf-8",
    )
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(
        f"# image: python:3.13\nservices:\n  db:\n    image: postgres:16\n"
        f"steps:\n  - run: |\n      aquasec/trivy:0.58.2 image my-img\n"
        f"  - uses: docker://alpine@sha256:{_DIGEST64}\n",
        encoding="utf-8",
    )
    (tmp_path / "compose.dev.yml").write_text(
        "# image: redis:7\nservices:\n  cache:\n    image: redis:7\n",
        encoding="utf-8",
    )
    (tmp_path / "Dockerfile").write_text(
        f"# FROM ignored:1\nFROM python:3.13@sha256:{_DIGEST64} AS builder\n"
        "COPY --from=builder /uv /uv\n"
        "COPY --from=external:latest /bin /bin\n"
        'RUN uv pip install "pkg @ git+https://github.com/org/repo.git@main"\n',
        encoding="utf-8",
    )

    assert len(workflow_and_action_yaml_files(tmp_path)) == 2
    assert find_unpinned_github_actions(tmp_path) == []
    assert find_unpinned_docker_images(tmp_path) == [
        Finding(
            check="container-digest",
            severity="error",
            path="Dockerfile",
            line=4,
            message="Unpinned COPY --from 'external:latest'",
        ),
        Finding(
            check="wheel-hashes",
            severity="error",
            path="Dockerfile",
            message="Git 'uv pip install' must pin a 40-char SHA and pass '--no-deps'",
        ),
        Finding(
            check="container-digest",
            severity="error",
            path=".github/workflows/ci.yml",
            line=4,
            message="Unpinned service image 'postgres:16'",
        ),
        Finding(
            check="container-digest",
            severity="error",
            path=".github/workflows/ci.yml",
            line=7,
            message="Unpinned docker image 'aquasec/trivy:0.58.2'",
        ),
        Finding(
            check="container-digest",
            severity="error",
            path="compose.dev.yml",
            line=4,
            message="Unpinned compose image 'redis:7'",
        ),
    ]
    assert is_sha_pinned_action("") is False
    assert is_sha_pinned_action("docker://alpine:3.20") is False


@settings(max_examples=25)
@given(
    hex40=st.text(min_size=40, max_size=40, alphabet="0123456789abcdef"),
    hex64=st.text(min_size=64, max_size=64, alphabet="0123456789abcdef"),
)
def test_sha_and_digest_validators_property(hex40: str, hex64: str) -> None:
    """40-char hex SHAs and 64-char sha256 digests are accepted while short refs fail."""
    assert is_sha_pinned_action(f"actions/checkout@{hex40}") is True
    assert is_sha_pinned_action(f"actions/checkout@{hex40[:39]}") is False
    assert is_digest_pinned_image(f"postgres:16@sha256:{hex64}") is True
    assert is_digest_pinned_image(f"postgres:16@sha256:{hex64[:63]}") is False
