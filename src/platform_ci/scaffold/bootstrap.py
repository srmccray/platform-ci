"""Polyrepo governance bootstrapper generating SHA-pinned workflows, Dependabot, and AGENTS.md."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_CUSTOM_START = "<!-- BEGIN CUSTOM INVARIANTS -->"
_CUSTOM_END = "<!-- END CUSTOM INVARIANTS -->"
_PLATFORM_CI_START = "<!-- platform-ci:begin -->"
_PLATFORM_CI_END = "<!-- platform-ci:end -->"
_PLATFORM_CI_RULES = (
    f"{_PLATFORM_CI_START}\n"
    "- **Zero-Runtime-Bloat Stdlib CI (`platform-ci ADR-0013`)**: Keep `platform-ci` strictly in dev dependencies.\n"
    "- **Immutable Supply-Chain Pinning (`platform-ci ADR-0014`)**: Pin Actions to 40-char SHAs and images to `@sha256:` digests.\n"
    "- **Upstream-First Polyrepo Contracts (`platform-ci ADR-0015`)**: Consume `platform-ci` reusable workflows by 40-char SHA.\n"
    "- **Automated First-Party Pin Bumps (`platform-ci ADR-0016`)**: Use conventional commits and `bump-pins.yml` with `first_party_owners`.\n"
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
    """Outcome of generating or checking polyrepo governance scaffolding."""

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


def _render_templates(*, ci_sha: str, service_name: str) -> dict[str, str]:
    wf_prefix = "srmccray/platform-ci/.github/workflows"
    return {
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
        ".github/workflows/bump-pins.yml": (
            f"name: Bump first-party pins ({service_name})\n\n"
            "on:\n"
            "  repository_dispatch:\n"
            "    types: [first-party-release]\n"
            "  workflow_dispatch:\n"
            "    inputs:\n"
            '      repo: { description: "Provider (owner/name)", required: true, type: string }\n'
            '      tag: { description: "Release tag", required: true, type: string }\n'
            '      sha: { description: "40-char release SHA", required: true, type: string }\n'
            '      bump: { description: "major | minor | patch", required: false, type: string, default: patch }\n\n'
            "permissions:\n  contents: read\n\n"
            "concurrency:\n"
            "  group: bump-pins-${{ github.event.client_payload.repo || inputs.repo }}\n"
            "  cancel-in-progress: false\n\n"
            "jobs:\n  bump:\n"
            f"    uses: {wf_prefix}/reusable-bump-pins.yml@{ci_sha}\n"
            "    with:\n"
            "      repo: ${{ github.event.client_payload.repo || inputs.repo }}\n"
            "      tag: ${{ github.event.client_payload.tag || inputs.tag }}\n"
            "      sha: ${{ github.event.client_payload.sha || inputs.sha }}\n"
            "      bump: ${{ github.event.client_payload.bump || inputs.bump }}\n"
            "    secrets:\n"
            "      client-id: ${{ secrets.PLATFORM_BOT_CLIENT_ID }}\n"
            "      private-key: ${{ secrets.PLATFORM_BOT_PRIVATE_KEY }}\n"
        ),
        ".github/workflows/update-pin-prs.yml": (
            f"name: Update pin PRs ({service_name})\n\n"
            "on:\n  push:\n    branches: [main]\n\n"
            "permissions:\n  contents: read\n\n"
            "concurrency:\n  group: update-pin-prs\n  cancel-in-progress: true\n\n"
            "jobs:\n  update:\n"
            f"    uses: {wf_prefix}/reusable-update-pin-prs.yml@{ci_sha}\n"
            "    secrets:\n"
            "      client-id: ${{ secrets.PLATFORM_BOT_CLIENT_ID }}\n"
            "      private-key: ${{ secrets.PLATFORM_BOT_PRIVATE_KEY }}\n"
        ),
        ".github/workflows/mutation.yml": (
            f"name: Mutation Gate ({service_name})\n\n"
            "on:\n  schedule:\n    - cron: '0 6 * * 1'\n  workflow_dispatch:\n\n"
            "permissions:\n  contents: read\n\n"
            "jobs:\n  mutation:\n"
            f"    uses: {wf_prefix}/reusable-mutation.yml@{ci_sha}\n"
            '    with:\n      min-score: "80"\n'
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
    }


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
    """Generate or verify repo-agnostic governance scaffolding in target_dir."""
    del stack_name  # Kept for CLI/API backwards compatibility (ADR-0017).
    norm_sha = validate_ci_sha(ci_sha)
    root = target_dir.resolve()
    rendered = _render_templates(ci_sha=norm_sha, service_name=service_name)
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
