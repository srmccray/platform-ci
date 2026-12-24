"""Architectural invariant checks: file length limits, DDD domain purity, and BC DAG."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

from platform_ci.core import Finding, InvariantsConfig


def _is_grandfathered(rel_posix: str, name: str, grandfathered: tuple[str, ...]) -> bool:
    return rel_posix in grandfathered or name in grandfathered


def check_file_limits(root: Path, config: InvariantsConfig | None = None) -> list[Finding]:
    """Return Findings for files exceeding max_lines (error) or warn_lines (warning)."""
    cfg = config or InvariantsConfig()
    findings: list[Finding] = []
    for folder in cfg.source_roots:
        base = root / folder
        if not base.is_dir():
            continue
        for file_path in sorted(base.rglob("*")):
            if not file_path.is_file() or file_path.suffix not in cfg.source_exts:
                continue
            rel = file_path.relative_to(root)
            if any(part in cfg.ignore_dirs for part in rel.parts):
                continue
            rel_posix = rel.as_posix()
            if _is_grandfathered(rel_posix, file_path.name, cfg.grandfathered):
                continue
            lines = len(file_path.read_text(encoding="utf-8", errors="replace").splitlines())
            if lines > cfg.max_lines:
                findings.append(
                    Finding(
                        check="file-limits",
                        severity="error",
                        path=rel_posix,
                        message=f"Hard file limit (>{cfg.max_lines}): {lines} lines",
                    )
                )
            elif lines >= cfg.warn_lines:
                findings.append(
                    Finding(
                        check="file-limits",
                        severity="warning",
                        path=rel_posix,
                        message=f"Proactive limit (>={cfg.warn_lines}): {lines} lines",
                    )
                )
    return findings


def _load_mutmut_only_mutate(root: Path) -> list[Path] | None:
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return None
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    mutmut_cfg = data.get("tool", {}).get("mutmut", {})
    if not isinstance(mutmut_cfg, dict) or "only_mutate" not in mutmut_cfg:
        return None
    raw_list = mutmut_cfg.get("only_mutate", [])
    if not isinstance(raw_list, list) or not raw_list:
        return None
    return [root / str(rel) for rel in raw_list]


def check_ddd_purity(root: Path, config: InvariantsConfig | None = None) -> list[Finding]:
    """Ensure pure domain modules import zero forbidden infra packages and sync with mutmut."""
    cfg = config or InvariantsConfig()
    findings: list[Finding] = []
    src_dir = root / "src"
    discovered = sorted(src_dir.rglob("domain.py")) if src_dir.is_dir() else []

    only_mutate = _load_mutmut_only_mutate(root)
    if only_mutate is not None:
        only_mutate_resolved = {p.resolve() for p in only_mutate}
        for dom in discovered:
            if dom.resolve() not in only_mutate_resolved:
                findings.append(
                    Finding(
                        check="ddd-purity",
                        severity="error",
                        path=dom.relative_to(root).as_posix(),
                        message="Domain module missing from [tool.mutmut] only_mutate",
                    )
                )
        candidate_map = {p.resolve(): p for p in [*only_mutate, *discovered]}
    else:
        candidate_map = {p.resolve(): p for p in discovered}

    for rel_extra in cfg.extra_domain_modules:
        extra_path = root / rel_extra
        candidate_map[extra_path.resolve()] = extra_path

    forbidden = frozenset(cfg.forbidden_domain_imports)
    for mod_path in sorted(candidate_map.values(), key=lambda p: p.as_posix()):
        rel_posix = mod_path.relative_to(root).as_posix() if mod_path.is_relative_to(root) else str(mod_path)
        if not mod_path.is_file():
            findings.append(
                Finding(
                    check="ddd-purity",
                    severity="error",
                    path=rel_posix,
                    message="Missing domain module",
                )
            )
            continue
        tree = ast.parse(mod_path.read_text(encoding="utf-8"), filename=str(mod_path))
        for node in ast.walk(tree):
            tops: list[str] = []
            if isinstance(node, ast.Import):
                tops = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                tops = [node.module.split(".", 1)[0]]
            for top in tops:
                if top in forbidden:
                    findings.append(
                        Finding(
                            check="ddd-purity",
                            severity="error",
                            path=rel_posix,
                            line=getattr(node, "lineno", None),
                            message=f"Forbidden domain import '{top}'",
                        )
                    )
    return findings


def _detect_dag_cycle(allowed_map: dict[str, frozenset[str]]) -> list[str] | None:
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def _dfs(node: str) -> list[str] | None:
        visiting.add(node)
        stack.append(node)
        for nxt in sorted(allowed_map.get(node, ())):
            if nxt in visiting:
                idx = stack.index(nxt)
                return [*stack[idx:], nxt]
            if nxt not in visited:
                cyc = _dfs(nxt)
                if cyc is not None:
                    return cyc
        stack.pop()
        visiting.remove(node)
        visited.add(node)
        return None

    for key in sorted(allowed_map):
        if key not in visited:
            cyc = _dfs(key)
            if cyc is not None:
                return cyc
    return None


def _resolve_bc_for_file(rel_to_src: Path, bc_set: frozenset[str]) -> str | None:
    parts = rel_to_src.parts
    if not parts:
        return None
    if parts[0] in bc_set:
        return parts[0]
    if len(parts) >= 2 and parts[1] in bc_set:
        return parts[1]
    return None


def _extract_imported_bcs(
    tree: ast.AST,
    rel_to_src: Path,
    bc_set: frozenset[str],
) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    pkg_parts = list(rel_to_src.with_suffix("").parts[:-1])
    for node in ast.walk(tree):
        lineno = getattr(node, "lineno", 1)
        if isinstance(node, ast.Import):
            for alias in node.names:
                for part in alias.name.split("."):
                    if part in bc_set:
                        hits.append((lineno, part))
                        break
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                up = node.level - 1
                base = pkg_parts[: len(pkg_parts) - up] if up <= len(pkg_parts) else []
                mod_parts = [*base, *(node.module.split(".") if node.module else [])]
            elif node.module:
                mod_parts = node.module.split(".")
            else:
                mod_parts = []
            for part in mod_parts:
                if part in bc_set:
                    hits.append((lineno, part))
                    break
    return hits


def check_bounded_context_dag(root: Path, config: InvariantsConfig | None = None) -> list[Finding]:
    """Ensure bounded contexts strictly follow the configured acyclic dependency DAG."""
    cfg = config or InvariantsConfig()
    findings: list[Finding] = []
    bc_set = frozenset(cfg.bc_names)

    if cfg.allowed_bc_deps:
        allowed_map = {bc: frozenset(deps) for bc, deps in cfg.allowed_bc_deps}
        cycle = _detect_dag_cycle(allowed_map)
        if cycle is not None:
            findings.append(
                Finding(
                    check="bc-dag",
                    severity="error",
                    message=f"Bounded-context DAG configuration contains cycle: {' -> '.join(cycle)}",
                )
            )

    src_dir = root / "src"
    if not src_dir.is_dir():
        return findings

    for py_file in sorted(src_dir.rglob("*.py")):
        rel = py_file.relative_to(src_dir)
        bc = _resolve_bc_for_file(rel, bc_set)
        if bc is None:
            continue
        allowed = cfg.deps_for(bc)
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for lineno, target in _extract_imported_bcs(tree, rel, bc_set):
            if target == bc:
                continue
            if allowed is not None:
                violates = target not in allowed
            else:
                violates = bc == "core"
            if violates:
                findings.append(
                    Finding(
                        check="bc-dag",
                        severity="error",
                        path=f"src/{rel.as_posix()}",
                        line=lineno,
                        message=f"DAG violation: '{bc}' imports '{target}'",
                    )
                )
    return findings
