"""Configuration loader for [tool.platform_ci.*] in pyproject.toml."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


def _str_tuple(raw: object, default: tuple[str, ...]) -> tuple[str, ...]:
    if isinstance(raw, list):
        return tuple(str(item).strip() for item in raw if str(item).strip())
    return default


def _allowed_deps_tuple(raw: object) -> tuple[tuple[str, tuple[str, ...]], ...]:
    if not isinstance(raw, Mapping):
        return ()
    entries: list[tuple[str, tuple[str, ...]]] = []
    for bc, deps in sorted(raw.items()):
        dep_tuple = _str_tuple(deps, ())
        entries.append((str(bc).strip(), dep_tuple))
    return tuple(entries)


@dataclass(frozen=True)
class InvariantsConfig:
    """Configuration for platform_ci.invariants checks."""

    source_roots: tuple[str, ...] = (
        "src",
        "tests",
        "scripts",
        "alembic",
        "web",
        "portal",
        "infra",
        "packages",
    )
    source_exts: tuple[str, ...] = (".py", ".ts", ".tsx", ".js", ".mjs", ".css", ".html")
    ignore_dirs: tuple[str, ...] = (
        "node_modules",
        ".cdk.out",
        "__pycache__",
        ".venv",
        ".git",
        "dist",
        "site",
        "mutants",
        ".worktrees",
    )
    grandfathered: tuple[str, ...] = ()
    max_lines: int = 499
    warn_lines: int = 400
    bc_names: tuple[str, ...] = (
        "core",
        "invariants",
        "supply_chain",
        "specops_guard",
        "aws_preflight",
        "scaffold",
        "release",
        "cli",
    )
    allowed_bc_deps: tuple[tuple[str, tuple[str, ...]], ...] = ()
    extra_domain_modules: tuple[str, ...] = ()
    forbidden_domain_imports: tuple[str, ...] = (
        "fastapi",
        "starlette",
        "sqlalchemy",
        "httpx",
        "boto3",
        "identity_client",
        "alembic",
    )
    css_styles_dir: str = "web/src/styles"

    def deps_for(self, bc: str) -> frozenset[str] | None:
        """Return allowed dependency BCs for `bc` when allowed_bc_deps is configured."""
        if not self.allowed_bc_deps:
            return None
        mapping = dict(self.allowed_bc_deps)
        if bc not in mapping:
            return frozenset()
        return frozenset(mapping[bc])

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> InvariantsConfig:
        """Build InvariantsConfig from a [tool.platform_ci.invariants] table."""
        defaults = cls()
        max_lines_raw = raw.get("max_lines", defaults.max_lines)
        warn_lines_raw = raw.get("warn_lines", defaults.warn_lines)
        return cls(
            source_roots=_str_tuple(raw.get("source_roots"), defaults.source_roots),
            source_exts=_str_tuple(raw.get("source_exts"), defaults.source_exts),
            ignore_dirs=_str_tuple(raw.get("ignore_dirs"), defaults.ignore_dirs),
            grandfathered=_str_tuple(raw.get("grandfathered"), defaults.grandfathered),
            max_lines=int(max_lines_raw) if isinstance(max_lines_raw, int) else defaults.max_lines,
            warn_lines=(
                int(warn_lines_raw) if isinstance(warn_lines_raw, int) else defaults.warn_lines
            ),
            bc_names=_str_tuple(raw.get("bc_names"), defaults.bc_names),
            allowed_bc_deps=_allowed_deps_tuple(raw.get("allowed_bc_deps")),
            extra_domain_modules=_str_tuple(
                raw.get("extra_domain_modules"), defaults.extra_domain_modules
            ),
            forbidden_domain_imports=_str_tuple(
                raw.get("forbidden_domain_imports"), defaults.forbidden_domain_imports
            ),
            css_styles_dir=str(raw.get("css_styles_dir", defaults.css_styles_dir)),
        )


@dataclass(frozen=True)
class SupplyChainConfig:
    """Configuration for platform_ci.supply_chain checks."""

    node_dirs: tuple[str, ...] = ("infra", "web")
    cdn_html_globs: tuple[str, ...] = ("web/index.html", "portal/**/*.html")
    git_sha_packages: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> SupplyChainConfig:
        """Build SupplyChainConfig from a [tool.platform_ci.supply_chain] table."""
        defaults = cls()
        return cls(
            node_dirs=_str_tuple(raw.get("node_dirs"), defaults.node_dirs),
            cdn_html_globs=_str_tuple(raw.get("cdn_html_globs"), defaults.cdn_html_globs),
            git_sha_packages=_str_tuple(raw.get("git_sha_packages"), defaults.git_sha_packages),
        )


@dataclass(frozen=True)
class AwsPreflightConfig:
    """Configuration for platform_ci.aws_preflight checks."""

    region: str = "us-east-1"
    stack_prefix: str = "ServiceStack"
    ssm_prefix: str = "service/prod"
    function_name: str = "service-api"
    ecr_repo_name: str = "service-api"
    bucket_prefix: str = "servicestack"
    bucket_name: str = ""
    distribution_id: str = ""

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> AwsPreflightConfig:
        """Build AwsPreflightConfig from a [tool.platform_ci.aws] table."""
        defaults = cls()
        return cls(
            region=str(raw.get("region", defaults.region)),
            stack_prefix=str(raw.get("stack_prefix", defaults.stack_prefix)),
            ssm_prefix=str(raw.get("ssm_prefix", defaults.ssm_prefix)),
            function_name=str(raw.get("function_name", defaults.function_name)),
            ecr_repo_name=str(raw.get("ecr_repo_name", defaults.ecr_repo_name)),
            bucket_prefix=str(raw.get("bucket_prefix", defaults.bucket_prefix)),
            bucket_name=str(raw.get("bucket_name", defaults.bucket_name)),
            distribution_id=str(raw.get("distribution_id", defaults.distribution_id)),
        )


@dataclass(frozen=True)
class BranchProtectionConfig:
    """Configuration for GitHub branch protection verification."""

    repo: str = ""
    branch: str = "main"
    required_checks: tuple[str, ...] = ("SpecOps Invariant & Health Check",)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> BranchProtectionConfig:
        """Build BranchProtectionConfig from a [tool.platform_ci.branch_protection] table."""
        defaults = cls()
        return cls(
            repo=str(raw.get("repo", defaults.repo)),
            branch=str(raw.get("branch", defaults.branch)),
            required_checks=_str_tuple(raw.get("required_checks"), defaults.required_checks),
        )


@dataclass(frozen=True)
class SpecopsGuardConfig:
    """Configuration for SpecOps PMaC graph verification."""

    require_prs_on_complete: bool = True
    first_party_owners: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> SpecopsGuardConfig:
        """Build SpecopsGuardConfig from a [tool.platform_ci.specops_guard] table."""
        defaults = cls()
        raw_req = raw.get("require_prs_on_complete", defaults.require_prs_on_complete)
        return cls(
            require_prs_on_complete=bool(raw_req)
            if isinstance(raw_req, bool)
            else defaults.require_prs_on_complete,
            first_party_owners=_str_tuple(
                raw.get("first_party_owners"), defaults.first_party_owners
            ),
        )


@dataclass(frozen=True)
class ReleaseConfig:
    """Configuration for conventional-commit releases ([tool.platform_ci.release])."""

    tag_prefix: str = "v"
    path: str = ""
    initial_version: str = "0.1.0"
    consumers: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> ReleaseConfig:
        """Build ReleaseConfig; consumers are ``owner/name`` repositories to notify."""
        defaults = cls()
        return cls(
            tag_prefix=str(raw.get("tag_prefix", defaults.tag_prefix)),
            path=str(raw.get("path", defaults.path)),
            initial_version=str(raw.get("initial_version", defaults.initial_version)),
            consumers=_str_tuple(raw.get("consumers"), defaults.consumers),
        )


DEFAULT_PRE_PUSH_COMMANDS: tuple[str, ...] = (
    "uv lock --check",
    "uv run ruff check src tests",
    "uv run mypy src",
    "uv run pytest",
)


@dataclass(frozen=True)
class HooksConfig:
    """Configuration for worktree-safe git hooks ([tool.platform_ci.hooks])."""

    pre_push: tuple[str, ...] = DEFAULT_PRE_PUSH_COMMANDS

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> HooksConfig:
        """Build HooksConfig; blank commands are dropped, an empty list keeps the default."""
        commands = tuple(
            c.strip()
            for c in _str_tuple(raw.get("pre_push"), DEFAULT_PRE_PUSH_COMMANDS)
            if c.strip()
        )
        return cls(pre_push=commands or DEFAULT_PRE_PUSH_COMMANDS)


@dataclass(frozen=True)
class PlatformCiConfig:
    """Top-level platform-ci configuration loaded from pyproject.toml."""

    invariants: InvariantsConfig = InvariantsConfig()
    supply_chain: SupplyChainConfig = SupplyChainConfig()
    aws: AwsPreflightConfig = AwsPreflightConfig()
    branch_protection: BranchProtectionConfig = BranchProtectionConfig()
    specops_guard: SpecopsGuardConfig = SpecopsGuardConfig()
    hooks: HooksConfig = HooksConfig()
    release: ReleaseConfig = ReleaseConfig()

    @classmethod
    def from_pyproject(cls, repo_root: Path) -> PlatformCiConfig:
        """Load [tool.platform_ci] overrides from repo_root/pyproject.toml."""
        pyproject_path = repo_root / "pyproject.toml"
        if not pyproject_path.is_file():
            return cls()
        data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        tool_cfg = data.get("tool", {})
        if not isinstance(tool_cfg, Mapping):
            return cls()
        pci = tool_cfg.get("platform_ci", {})
        if not isinstance(pci, Mapping):
            return cls()

        inv_raw = pci.get("invariants", {})
        sc_raw = pci.get("supply_chain", {})
        aws_raw = pci.get("aws", {})
        bp_raw = pci.get("branch_protection", {})
        sg_raw = pci.get("specops_guard", {})
        hooks_raw = pci.get("hooks", {})
        rel_raw = pci.get("release", {})
        return cls(
            invariants=(
                InvariantsConfig.from_mapping(inv_raw)
                if isinstance(inv_raw, Mapping)
                else InvariantsConfig()
            ),
            supply_chain=(
                SupplyChainConfig.from_mapping(sc_raw)
                if isinstance(sc_raw, Mapping)
                else SupplyChainConfig()
            ),
            aws=(
                AwsPreflightConfig.from_mapping(aws_raw)
                if isinstance(aws_raw, Mapping)
                else AwsPreflightConfig()
            ),
            branch_protection=(
                BranchProtectionConfig.from_mapping(bp_raw)
                if isinstance(bp_raw, Mapping)
                else BranchProtectionConfig()
            ),
            specops_guard=(
                SpecopsGuardConfig.from_mapping(sg_raw)
                if isinstance(sg_raw, Mapping)
                else SpecopsGuardConfig()
            ),
            hooks=HooksConfig.from_mapping(hooks_raw)
            if isinstance(hooks_raw, Mapping)
            else HooksConfig(),
            release=ReleaseConfig.from_mapping(rel_raw)
            if isinstance(rel_raw, Mapping)
            else ReleaseConfig(),
        )
