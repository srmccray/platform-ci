"""Polyrepo service bootstrapper generating SHA-pinned workflows, Dependabot, hooks, and Dockerfile."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_CHECKOUT_SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
_UV_SHA = "36300bab3f61b84e19f32b6bd26b7897f3c7e951"
_PYTHON_SHA = "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"
_UV_IMG_DIGEST = "9a23023be68b2ed09750ae636228e903a54a05ea56ed03a934d00fe9fbeded4b"
_LAMBDA_IMG_DIGEST = "52dd585ea7dcaf2f13d7fc3c8413472c9afac1747dd56177e37bdaa94852c23a"
_CUSTOM_START = "<!-- BEGIN CUSTOM INVARIANTS -->"
_CUSTOM_END = "<!-- END CUSTOM INVARIANTS -->"
_PLATFORM_CI_START = "<!-- platform-ci:begin -->"
_PLATFORM_CI_END = "<!-- platform-ci:end -->"
_PLATFORM_CI_RULES = (
    f"{_PLATFORM_CI_START}\n"
    "- **Zero-Runtime-Bloat Stdlib CI (`platform-ci ADR-0013`)**: Keep `platform-ci` strictly in dev dependencies.\n"
    "- **Immutable Supply-Chain Pinning (`platform-ci ADR-0014`)**: Pin Actions to 40-char SHAs and images to `@sha256:` digests.\n"
    "- **Upstream-First Polyrepo Contracts (`platform-ci ADR-0015`)**: Consume `platform-ci` reusable workflows by 40-char SHA.\n"
    f"{_PLATFORM_CI_END}"
)
_CUSTOM_BLOCK = f"{_CUSTOM_START}\n{_PLATFORM_CI_RULES}\n{_CUSTOM_END}"
_LEGACY_LINES = frozenset(
    {
        "4. **Zero-Runtime-Bloat Stdlib CI (`ADR-0013`)**: Keep `platform-ci` strictly in dev dependencies.",
        "5. **Immutable Supply-Chain Pinning (`ADR-0014`)**: Pin Actions to 40-char SHAs and images to `@sha256:` digests.",
        "6. **Upstream-First Polyrepo Contracts (`ADR-0015`)**: Consume `platform-ci` reusable workflows by 40-char SHA.",
    }
)
_OUTER_RE = re.compile(
    rf"{re.escape(_CUSTOM_START)}((?:(?!{re.escape(_CUSTOM_START)}).)*?){re.escape(_CUSTOM_END)}",
    re.DOTALL,
)
_INNER_RE = re.compile(
    rf"{re.escape(_PLATFORM_CI_START)}((?:(?!{re.escape(_PLATFORM_CI_START)}).)*?){re.escape(_PLATFORM_CI_END)}",
    re.DOTALL,
)


@dataclass(frozen=True)
class BootstrapReport:
    """Outcome of generating or checking polyrepo service scaffolding."""

    target_dir: str
    ci_sha: str
    dry_run: bool
    check_only: bool
    written: tuple[str, ...]
    drifted: tuple[str, ...]
    compliant: bool

    def to_dict(self) -> dict[str, object]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "target_dir": self.target_dir,
            "ci_sha": self.ci_sha,
            "dry_run": self.dry_run,
            "check_only": self.check_only,
            "written": list(self.written),
            "drifted": list(self.drifted),
            "compliant": self.compliant,
        }

    def to_json(self) -> str:
        """Serialize report to pretty-printed JSON."""
        return json.dumps(self.to_dict(), indent=2)

    def format_text(self) -> str:
        """Format report as a single diagnostic summary line."""
        status = "OK" if self.compliant else "FAIL"
        return (
            f"{status}: bootstrap dir={self.target_dir} "
            f"(written={len(self.written)}, drifted={list(self.drifted)})"
        )


def validate_ci_sha(ci_sha: str) -> str:
    """Validate that ci_sha is a lowercase 40-character hexadecimal Git SHA."""
    cleaned = ci_sha.strip()
    if not _SHA40_RE.match(cleaned):
        raise ValueError(f"--ci-sha must be a 40-char lowercase hex SHA, got '{ci_sha}'")
    return cleaned


def _render_templates(
    *,
    ci_sha: str,
    service_name: str,
    stack_name: str,
) -> dict[str, str]:
    wf_prefix = "srmccray/platform-ci/.github/workflows"
    templates: dict[str, str] = {
        ".github/dependabot.yml": (
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: github-actions\n"
            '    directory: "/"\n'
            "    schedule:\n      interval: monthly\n"
            "    open-pull-requests-limit: 0\n"
            "  - package-ecosystem: pip\n"
            '    directory: "/"\n'
            "    schedule:\n      interval: monthly\n"
            "    open-pull-requests-limit: 0\n"
            "  - package-ecosystem: npm\n"
            '    directory: "/infra"\n'
            "    schedule:\n      interval: monthly\n"
            "    open-pull-requests-limit: 0\n"
            "  - package-ecosystem: docker\n"
            '    directory: "/"\n'
            "    schedule:\n      interval: monthly\n"
            "    open-pull-requests-limit: 0\n"
        ),
        ".github/workflows/ci.yml": (
            f"name: CI ({service_name})\n\n"
            "on:\n  push:\n    branches: [main]\n  pull_request:\n    branches: [main]\n\n"
            "permissions:\n  contents: read\n  pull-requests: read\n\n"
            "jobs:\n  ci:\n    runs-on: ubuntu-latest\n    steps:\n"
            f"      - uses: actions/checkout@{_CHECKOUT_SHA}\n"
            "        with:\n          fetch-depth: 0\n"
            f"      - uses: astral-sh/setup-uv@{_UV_SHA}\n"
            '        with:\n          version: "0.9.26"\n          enable-cache: true\n'
            f"      - uses: actions/setup-python@{_PYTHON_SHA}\n"
            '        with:\n          python-version: "3.13"\n'
            "      - run: uv sync --locked\n"
            "      - run: uv run platform-ci invariants --all\n"
            "      - run: uv run platform-ci supply-chain\n"
            "      - run: uv run platform-ci specops-guard --check-graph\n"
            "      - run: uv run pytest\n"
        ),
        ".github/workflows/deploy.yml": (
            f"name: Deploy ({service_name})\n\n"
            "on:\n  push:\n    branches: [main]\n  pull_request:\n    branches: [main]\n\n"
            "permissions:\n  contents: read\n  id-token: write\n  pull-requests: read\n\n"
            "jobs:\n  deploy:\n"
            f"    uses: {wf_prefix}/reusable-deploy-serverless.yml@{ci_sha}\n"
            "    with:\n"
            f"      stack-name: {stack_name}\n"
            f"      ssm-prefix: {service_name}/prod\n"
            f"      function-name: {service_name}\n"
            f"      ecr-repo-name: {service_name}\n"
            "    secrets:\n"
            "      AWS_DEPLOY_ROLE_ARN: ${{ secrets.AWS_DEPLOY_ROLE_ARN }}\n"
        ),
        ".github/workflows/mutation.yml": (
            f"name: Mutation Gate ({service_name})\n\n"
            "on:\n  schedule:\n    - cron: '0 6 * * 1'\n  workflow_dispatch:\n\n"
            "permissions:\n  contents: read\n\n"
            "jobs:\n  mutation:\n"
            f"    uses: {wf_prefix}/reusable-mutation.yml@{ci_sha}\n"
            '    with:\n      min-score: "80"\n'
        ),
        ".github/workflows/canary.yml": (
            f"name: Canary ({service_name})\n\n"
            "on:\n  schedule:\n    - cron: '17 * * * *'\n  workflow_dispatch:\n\n"
            "permissions:\n  contents: read\n\n"
            "jobs:\n  canary:\n"
            f"    uses: {wf_prefix}/reusable-canary.yml@{ci_sha}\n"
            "    with:\n      base-url: ${{ vars.SERVICE_URL }}\n"
        ),
        ".github/workflows/deploy-pages.yml": (
            f"name: Deploy Pages ({service_name})\n\n"
            "on:\n  workflow_dispatch:\n\n"
            "permissions:\n  contents: read\n  pages: write\n  id-token: write\n\n"
            "jobs:\n  pages:\n"
            f"    uses: {wf_prefix}/reusable-deploy-pages.yml@{ci_sha}\n"
            f"    with:\n      site-title: {service_name}\n"
        ),
        ".github/workflows/dependency-audit.yml": (
            f"name: Dependency Audit ({service_name})\n\n"
            "on:\n  schedule:\n    - cron: '0 8 1 * *'\n  workflow_dispatch:\n\n"
            "permissions:\n  contents: read\n\n"
            "jobs:\n  audit:\n"
            f"    uses: {wf_prefix}/reusable-dependency-audit.yml@{ci_sha}\n"
            '    with:\n      cooldown-days: "7"\n'
        ),
        "Dockerfile": (
            f"FROM ghcr.io/astral-sh/uv:0.9.26@sha256:{_UV_IMG_DIGEST} AS uv\n"
            "FROM public.ecr.aws/lambda/python:3.13@sha256:"
            f"{_LAMBDA_IMG_DIGEST}\n"
            "COPY --from=uv /uv /bin/uv\n"
            "WORKDIR ${LAMBDA_TASK_ROOT}\n"
            "COPY pyproject.toml uv.lock ./\n"
            "RUN uv export --frozen --no-dev --no-editable -o /tmp/requirements.txt \\\n"
            "    && pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \\\n"
            "    && rm -f /tmp/requirements.txt\n"
            "COPY src/ ./src/\n"
            'CMD ["app.main.handler"]\n'
        ),
    }
    return templates


def merge_agents_custom_invariants(existing_text: str | None) -> str:
    """Idempotently merge platform-ci custom invariants into AGENTS.md content."""
    if existing_text is None:
        return f"# Agent Operating Manual\n\n{_CUSTOM_BLOCK}\n"
    match = _OUTER_RE.search(existing_text)
    if match is None:
        sep = "" if existing_text.endswith("\n\n") else ("\n" if existing_text.endswith("\n") else "\n\n")
        return f"{existing_text}{sep}{_CUSTOM_BLOCK}\n"
    inner = match.group(1)
    sub = _INNER_RE.search(inner)
    if sub is not None:
        new_inner = inner[: sub.start()] + _PLATFORM_CI_RULES + inner[sub.end() :]
        merged = f"{_CUSTOM_START}{new_inner}{_CUSTOM_END}"
    else:
        lines = [ln for ln in inner.splitlines() if ln.strip() not in _LEGACY_LINES]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        merged = (
            f"{_CUSTOM_START}\n" + "\n".join(lines) + f"\n{_PLATFORM_CI_RULES}\n{_CUSTOM_END}"
            if lines
            else _CUSTOM_BLOCK
        )
    return existing_text[: match.start()] + merged + existing_text[match.end() :]


def bootstrap_repository(
    target_dir: Path,
    *,
    ci_sha: str,
    service_name: str = "service-api",
    stack_name: str = "ServiceStack",
    check_only: bool = False,
    dry_run: bool = False,
    force: bool = False,
) -> BootstrapReport:
    """Generate or verify polyrepo CI & SpecOps scaffolding in target_dir."""
    norm_sha = validate_ci_sha(ci_sha)
    root = target_dir.resolve()
    rendered = _render_templates(
        ci_sha=norm_sha, service_name=service_name, stack_name=stack_name
    )
    agents_path = root / "AGENTS.md"
    existing_agents = agents_path.read_text(encoding="utf-8") if agents_path.is_file() else None
    rendered["AGENTS.md"] = merge_agents_custom_invariants(existing_agents)

    written: list[str] = []
    drifted: list[str] = []
    for rel_path, expected in rendered.items():
        dest = root / rel_path
        current = dest.read_text(encoding="utf-8") if dest.is_file() else None
        if current == expected:
            continue
        if check_only:
            drifted.append(rel_path)
            continue
        if current is not None and rel_path != "AGENTS.md" and not force:
            drifted.append(rel_path)
            continue
        if not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(expected, encoding="utf-8")
        written.append(rel_path)

    return BootstrapReport(
        target_dir=str(root),
        ci_sha=norm_sha,
        dry_run=dry_run,
        check_only=check_only,
        written=tuple(written),
        drifted=tuple(drifted),
        compliant=len(drifted) == 0,
    )
