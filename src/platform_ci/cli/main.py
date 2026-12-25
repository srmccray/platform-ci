"""Public CLI entrypoint for platform-ci with dynamic bounded-context plugin discovery."""

from __future__ import annotations

import argparse
import importlib
import sys
from collections.abc import Callable

from platform_ci import __version__

PLUGIN_MODULES: tuple[str, ...] = (
    "platform_ci.invariants.cli",
    "platform_ci.supply_chain.cli",
    "platform_ci.specops_guard.cli",
    "platform_ci.aws_preflight.cli",
    "platform_ci.scaffold.cli",
    "platform_ci.release.cli",
)


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level platform-ci argument parser and register available BC plugins."""
    parser = argparse.ArgumentParser(
        prog="platform-ci",
        description="Shared SpecOps, supply-chain, and AWS preflight CLI.",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Print package version and exit.",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")
    for mod_name in PLUGIN_MODULES:
        try:
            mod = importlib.import_module(mod_name)
        except ModuleNotFoundError as exc:
            if exc.name == mod_name:
                continue
            raise
        register_fn = getattr(mod, "register_cli", None)
        if callable(register_fn):
            register_fn(subparsers)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the platform-ci CLI frontdoor."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        sys.stdout.write(f"platform-ci {__version__}\n")
        return 0
    handler: Callable[[argparse.Namespace], int] | None = getattr(args, "handler", None)
    if callable(handler):
        return handler(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
