"""Public CLI entrypoint for platform-ci."""

from __future__ import annotations

import argparse
import sys

from platform_ci import __version__


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level platform-ci argument parser."""
    parser = argparse.ArgumentParser(
        prog="platform-ci",
        description="Shared SpecOps, supply-chain, and AWS preflight CLI.",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Print package version and exit.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the platform-ci CLI frontdoor."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        sys.stdout.write(f"platform-ci {__version__}\n")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
