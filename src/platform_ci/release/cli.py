"""CLI registration for ``platform-ci release next-version``."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from platform_ci.core import PlatformCiConfig
from platform_ci.release.versioning import format_tag, latest_tag, next_version, parse_version


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def _run_next_version(args: argparse.Namespace) -> int:
    root = Path(args.repo_root).resolve()
    cfg = PlatformCiConfig.from_pyproject(root).release
    prefix = cfg.tag_prefix if args.tag_prefix is None else args.tag_prefix
    path = cfg.path if args.path is None else args.path
    initial = parse_version(args.initial_version or cfg.initial_version)
    if initial is None:
        sys.stderr.write("FAIL: --initial-version must be X.Y.Z\n")
        return 1
    try:
        head = _git(root, "rev-parse", "HEAD").strip()
        tags = _git(root, "tag", "--list", f"{prefix}*", "--merged", "HEAD").splitlines()
        found = latest_tag(tags, prefix)
        rev_range = f"{found[0]}..HEAD" if found else "HEAD"
        log_args = ["log", "--format=%B%x00", rev_range]
        if path:
            log_args += ["--", path]
        messages = [m for m in _git(root, *log_args).split("\x00") if m.strip()]
    except RuntimeError as exc:
        sys.stderr.write(f"FAIL: {exc}\n")
        return 1

    result = next_version(found[1] if found else None, messages, initial)
    payload: dict[str, object] = {
        "release": result is not None,
        "current": found[0] if found else None,
        "next": format_tag(result[0], prefix) if result else None,
        "version": str(result[0]) if result else None,
        "bump": result[1] if result else None,
        "sha": head,
        "tag_prefix": prefix,
        "path": path,
        "consumers": list(cfg.consumers),
    }
    if args.github_output:
        with Path(args.github_output).open("a", encoding="utf-8") as fh:
            fh.write(f"release={'true' if result else 'false'}\n")
            fh.write(f"tag={payload['next'] or ''}\n")
            fh.write(f"bump={payload['bump'] or ''}\n")
            fh.write(f"sha={head}\n")
            fh.write(f"consumers={' '.join(cfg.consumers)}\n")
            names = ",".join(c.split("/", 1)[-1] for c in cfg.consumers)
            fh.write(f"consumer-names={names}\n")
    if args.json:
        sys.stdout.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    elif result:
        sys.stdout.write(f"{payload['current'] or '(none)'} -> {payload['next']} ({result[1]})\n")
    else:
        sys.stdout.write(f"No release: no feat/fix/perf/revert/breaking commits since {payload['current']}\n")
    return 0


def register_cli(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the ``release`` subcommand group."""
    release = subparsers.add_parser("release", help="Conventional-commit release versioning.")
    actions = release.add_subparsers(dest="release_command")
    nxt = actions.add_parser(
        "next-version", help="Compute the next tag from commits since the last release tag."
    )
    nxt.add_argument("--repo-root", default=".", help="Repository root path.")
    nxt.add_argument("--tag-prefix", default=None, help="Tag prefix (default: config or 'v').")
    nxt.add_argument("--path", default=None, help="Only count commits touching this path.")
    nxt.add_argument("--initial-version", default=None, help="First release version (X.Y.Z).")
    nxt.add_argument("--github-output", default=None, help="Append step outputs to this file.")
    nxt.add_argument("--json", action="store_true", help="Emit JSON output.")
    nxt.set_defaults(handler=_run_next_version)

    def _help(_args: argparse.Namespace) -> int:
        release.print_help()
        return 0

    release.set_defaults(handler=_help)
