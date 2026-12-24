"""Node exact/Git-SHA pinning, cross-file Git-SHA sync, zero-uvx, and zero-CDN checks."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from platform_ci.core import CheckReport, Finding, PlatformCiConfig, SupplyChainConfig
from platform_ci.supply_chain.actions_and_containers import (
    find_unpinned_docker_images,
    find_unpinned_github_actions,
    workflow_and_action_yaml_files,
)

_EXACT_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
_NPM_GIT_SHA_RE = re.compile(r"^git\+https://github\.com/[^/\s]+/[^#\s]+#[0-9a-f]{40}$")
_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_UVX_RE = re.compile(r"(?<![A-Za-z0-9_/-])uvx\s+")
_CDN_SCRIPT_RE = re.compile(r"<script\b[^>]*\bsrc=['\"]https?://", re.IGNORECASE)
_CDN_LINK_RE = re.compile(r"<link\b[^>]*\bhref=['\"]https?://", re.IGNORECASE)


def is_exact_npm_version(spec: str) -> bool:
    """Return True if npm spec is exact X.Y.Z semver or git+https://github.com/...#<40-hex>."""
    val = spec.strip()
    if not val:
        return False
    return bool(_EXACT_SEMVER_RE.match(val) or _NPM_GIT_SHA_RE.match(val))


def find_unpinned_node_deps(
    repo_root: Path, config: SupplyChainConfig | None = None
) -> list[Finding]:
    """Verify exact/Git-SHA pins, committed package-lock.json, and .npmrc guards in node_dirs."""
    cfg = config or SupplyChainConfig()
    findings: list[Finding] = []
    for raw_dir in cfg.node_dirs:
        pkg_dir = repo_root if raw_dir in (".", "") else repo_root / raw_dir
        prefix = "" if raw_dir in (".", "") else f"{raw_dir}/"
        pkg_json = pkg_dir / "package.json"
        if not pkg_json.is_file():
            continue
        data = json.loads(pkg_json.read_text(encoding="utf-8"))
        for section in ("dependencies", "devDependencies"):
            deps = data.get(section, {})
            if not isinstance(deps, dict):
                continue
            for name, spec in sorted(deps.items()):
                if not is_exact_npm_version(str(spec)):
                    findings.append(
                        Finding(
                            check="node-pins",
                            severity="error",
                            path=f"{prefix}package.json",
                            message=f"Non-exact {section} pin '{name}': '{spec}'",
                        )
                    )
        lock_file = pkg_dir / "package-lock.json"
        if not lock_file.is_file():
            findings.append(
                Finding(
                    check="node-pins",
                    severity="error",
                    path=f"{prefix}package-lock.json",
                    message="Missing committed package-lock.json",
                )
            )
        npmrc = pkg_dir / ".npmrc"
        if not npmrc.is_file():
            findings.append(
                Finding(
                    check="node-pins",
                    severity="error",
                    path=f"{prefix}.npmrc",
                    message="Missing .npmrc script/pin guard file",
                )
            )
        else:
            txt = npmrc.read_text(encoding="utf-8")
            for req in ("ignore-scripts=true", "save-exact=true", "package-lock=true"):
                if req not in txt:
                    findings.append(
                        Finding(
                            check="node-pins",
                            severity="error",
                            path=f"{prefix}.npmrc",
                            message=f"Missing '{req}' in .npmrc",
                        )
                    )
    return findings


def find_git_sha_package_drift(
    repo_root: Path, config: SupplyChainConfig | None = None
) -> list[Finding]:
    """Verify 40-char Git SHA parity across pyproject.toml, uv.lock, and optional Dockerfile."""
    cfg = config or SupplyChainConfig()
    if not cfg.git_sha_packages:
        return []
    pyproject = repo_root / "pyproject.toml"
    uv_lock = repo_root / "uv.lock"
    if not (pyproject.is_file() and uv_lock.is_file()):
        return []

    py_data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    sources = py_data.get("tool", {}).get("uv", {}).get("sources", {})
    lock_text = uv_lock.read_text(encoding="utf-8")
    dockerfile = repo_root / "Dockerfile"
    docker_text = dockerfile.read_text(encoding="utf-8") if dockerfile.is_file() else ""

    findings: list[Finding] = []
    for pkg in cfg.git_sha_packages:
        py_src = sources.get(pkg, {}) if isinstance(sources, dict) else {}
        py_sha = str(py_src.get("rev", "")) if isinstance(py_src, dict) else ""

        lock_re = re.compile(
            rf'name\s*=\s*"{re.escape(pkg)}".*?source\s*=\s*\{{\s*git\s*=\s*"[^"]*?rev=([0-9a-f]{{40}})',
            re.DOTALL,
        )
        m_lock = lock_re.search(lock_text)
        lock_sha = m_lock.group(1) if m_lock else ""

        shas: dict[str, str] = {"pyproject.toml": py_sha, "uv.lock": lock_sha}
        if docker_text and pkg in docker_text:
            m_doc = re.search(
                rf"{re.escape(pkg)}[^#\n\"']*git\+https://[^@\n\"']+@([0-9a-f]{{40}})",
                docker_text,
            )
            shas["Dockerfile"] = m_doc.group(1) if m_doc else ""

        missing = [name for name, val in shas.items() if not _SHA40_RE.match(val)]
        if missing:
            findings.append(
                Finding(
                    check="git-sha-sync",
                    severity="error",
                    path="pyproject.toml",
                    message=f"{pkg} missing 40-char git SHA in: {', '.join(missing)}",
                )
            )
        elif len(set(shas.values())) != 1:
            findings.append(
                Finding(
                    check="git-sha-sync",
                    severity="error",
                    path="pyproject.toml",
                    message=f"{pkg} SHA drift detected: {shas}",
                )
            )
        if _SHA40_RE.match(py_sha):
            wf_re = re.compile(
                rf"^\s*(?:-\s*)?uses:\s*['\"]?[^#\s'\"]*/{re.escape(pkg)}"
                r"(?:/[^@#\s'\"]+)?@([0-9a-f]{40})"
            )
            for wf in workflow_and_action_yaml_files(repo_root):
                rel = wf.relative_to(repo_root).as_posix()
                for line_no, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), 1):
                    if m_wf := wf_re.match(line):
                        wf_sha = m_wf.group(1)
                        if wf_sha != py_sha:
                            findings.append(
                                Finding(
                                    check="git-sha-sync",
                                    severity="error",
                                    path=rel,
                                    line=line_no,
                                    message=(
                                        f"{pkg} workflow SHA '{wf_sha}' differs from "
                                        f"pyproject.toml '{py_sha}'"
                                    ),
                                )
                            )
    return findings


def find_unpinned_uvx_calls(repo_root: Path) -> list[Finding]:
    """Verify zero bare uvx invocations exist in workflows, actions, hooks, or specops.toml."""
    findings: list[Finding] = []
    targets: list[Path] = workflow_and_action_yaml_files(repo_root)
    hooks_dir = repo_root / "scripts" / "hooks"
    if hooks_dir.is_dir():
        targets.extend(p for p in sorted(hooks_dir.iterdir()) if p.is_file())
    specops = repo_root / "specops.toml"
    if specops.is_file():
        targets.append(specops)

    for path in targets:
        rel = path.relative_to(repo_root).as_posix()
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if _UVX_RE.search(line):
                findings.append(
                    Finding(
                        check="no-uvx",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message="Unpinned 'uvx' call is forbidden (use 'uv run')",
                    )
                )
    return findings


def find_external_cdn_assets(
    repo_root: Path, config: SupplyChainConfig | None = None
) -> list[Finding]:
    """Verify static HTML entrypoints matching cdn_html_globs load zero external CDN assets."""
    cfg = config or SupplyChainConfig()
    findings: list[Finding] = []
    matched: list[Path] = []
    for pattern in cfg.cdn_html_globs:
        matched.extend(repo_root.glob(pattern))
    for html_path in sorted(set(matched), key=lambda p: p.as_posix()):
        if not html_path.is_file():
            continue
        rel = html_path.relative_to(repo_root).as_posix()
        for line_no, line in enumerate(html_path.read_text(encoding="utf-8").splitlines(), 1):
            if _CDN_SCRIPT_RE.search(line):
                findings.append(
                    Finding(
                        check="zero-cdn",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message="External CDN <script> is forbidden",
                    )
                )
            if _CDN_LINK_RE.search(line):
                findings.append(
                    Finding(
                        check="zero-cdn",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message="External CDN <link> is forbidden",
                    )
                )
    return findings


def run_supply_chain_checks(
    repo_root: Path, config: SupplyChainConfig | None = None
) -> CheckReport:
    """Run all ADR-0014 supply-chain checks and return an aggregated CheckReport."""
    cfg = config or PlatformCiConfig.from_pyproject(repo_root).supply_chain
    findings = [
        *find_unpinned_github_actions(repo_root),
        *find_unpinned_docker_images(repo_root),
        *find_unpinned_node_deps(repo_root, cfg),
        *find_git_sha_package_drift(repo_root, cfg),
        *find_unpinned_uvx_calls(repo_root),
        *find_external_cdn_assets(repo_root, cfg),
    ]
    return CheckReport(name="supply-chain", findings=tuple(findings))
