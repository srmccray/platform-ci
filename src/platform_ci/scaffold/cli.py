"""CLI registration for scaffold subcommands (smoke-check, lambda-smoke, build-docs, hooks, bootstrap)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from platform_ci.scaffold.bootstrap import bootstrap_repository
from platform_ci.scaffold.docs_builder import build_static_site
from platform_ci.scaffold.hooks import install_git_hooks
from platform_ci.scaffold.lambda_smoke import DEFAULT_MAX_ZIP_MB, run_lambda_smoke
from platform_ci.scaffold.smoke import run_smoke_checks


def _run_smoke_check(args: argparse.Namespace) -> int:
    passed, results = run_smoke_checks(
        args.base_url,
        check_db=bool(args.check_db),
        check_spa=not args.no_spa,
        spa_expect_redirect=args.spa_expect_redirect,
        check_oidc=bool(args.check_oidc),
        retries=args.retries,
        retry_delay=args.retry_delay,
        timeout=args.timeout,
    )
    if args.json:
        payload = {"passed": passed, "results": [item.to_dict() for item in results]}
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        stream = sys.stdout if passed else sys.stderr
        status = "OK" if passed else "FAIL"
        stream.write(f"{status}: smoke-check ({len(results)} checks)\n")
        for item in results:
            mark = "PASS" if item.passed else "FAIL"
            detail = f" ({item.error})" if item.error else f" (HTTP {item.status})"
            stream.write(f"  [{mark}] {item.name}: {item.url}{detail}\n")
    return 0 if passed else 1


def _run_lambda_smoke_cmd(args: argparse.Namespace) -> int:
    argv: list[str] = ["--max-zip-mb", str(args.max_zip_mb)]
    if args.handler_module:
        argv.extend(["--handler-module", args.handler_module])
    if args.zip_path:
        argv.extend(["--zip", args.zip_path])
    if args.check_db:
        argv.append("--check-db")
    if args.check_oidc:
        argv.append("--check-oidc")
    if args.default_test_env:
        argv.append("--default-test-env")
    for item in args.env:
        argv.extend(["--env", item])
    if args.json:
        argv.append("--json")
    return run_lambda_smoke(argv)


def _run_build_docs(args: argparse.Namespace) -> int:
    docs_dir = Path(args.docs_dir).resolve()
    out_dir = Path(args.out).resolve()
    openapi = Path(args.openapi_file).resolve() if args.openapi_file else None
    written = build_static_site(
        docs_dir,
        out_dir,
        base_url=args.base_url,
        site_title=args.site_title,
        openapi_file=openapi,
    )
    sys.stdout.write(f"OK: build-docs wrote {len(written)} file(s) to {out_dir}\n")
    return 0


def _run_hooks(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    try:
        report = install_git_hooks(repo_dir, check_only=bool(args.check))
    except ValueError as exc:
        sys.stderr.write(f"FAIL: {exc}\n")
        return 1
    output = report.to_json() if args.json else report.format_text()
    stream = sys.stdout if (args.json or report.compliant) else sys.stderr
    stream.write(output + "\n")
    return 0 if report.compliant else 1


def _run_bootstrap(args: argparse.Namespace) -> int:
    target = Path(args.dir).resolve()
    try:
        report = bootstrap_repository(
            target,
            ci_sha=args.ci_sha,
            service_name=args.service_name,
            stack_name=args.stack_name,
            check_only=bool(args.check),
            dry_run=bool(args.dry_run),
            force=bool(args.force),
        )
    except ValueError as exc:
        sys.stderr.write(f"FAIL: {exc}\n")
        return 1
    output = report.to_json() if args.json else report.format_text()
    stream = sys.stdout if (args.json or report.compliant) else sys.stderr
    stream.write(output + "\n")
    return 0 if report.compliant else 1


def register_cli(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register smoke-check, lambda-smoke, build-docs, hooks, and bootstrap subcommands."""
    smoke = subparsers.add_parser("smoke-check", help="Run zero-dep HTTP smoke checks.")
    smoke.add_argument("--base-url", required=True, help="Target service base URL.")
    smoke.add_argument("--check-db", action="store_true", help="Require DB readiness on /healthz.")
    smoke.add_argument("--no-spa", action="store_true", help="Skip root HTML check.")
    smoke.add_argument(
        "--spa-expect-redirect",
        metavar="PATH_PREFIX",
        default="",
        help="Gated SPA: expect / to redirect (unfollowed) to a path starting with this prefix.",
    )
    smoke.add_argument("--check-oidc", action="store_true", help="Verify JWKS & OIDC discovery.")
    smoke.add_argument("--retries", type=int, default=3, help="Retry attempts per endpoint.")
    smoke.add_argument("--retry-delay", type=float, default=1.0, help="Delay between retries (s).")
    smoke.add_argument("--timeout", type=float, default=5.0, help="Request timeout (s).")
    smoke.add_argument("--json", action="store_true", help="Emit JSON output.")
    smoke.set_defaults(handler=_run_smoke_check)

    lam = subparsers.add_parser("lambda-smoke", help="Verify Lambda zip budget & offline handler.")
    lam.add_argument("--handler-module", "--handler", dest="handler_module", default=None)
    lam.add_argument("--zip", dest="zip_path", default=None)
    lam.add_argument("--max-zip-mb", type=float, default=DEFAULT_MAX_ZIP_MB)
    lam.add_argument("--check-db", action="store_true")
    lam.add_argument("--check-oidc", action="store_true")
    lam.add_argument("--default-test-env", action="store_true")
    lam.add_argument("--env", action="append", default=[])
    lam.add_argument("--json", action="store_true")
    lam.set_defaults(handler=_run_lambda_smoke_cmd)

    docs = subparsers.add_parser("build-docs", help="Compile Diataxis Markdown docs into static HTML.")
    docs.add_argument("--docs-dir", default="docs", help="Source Markdown directory.")
    docs.add_argument("--out", default="site", help="Output HTML directory.")
    docs.add_argument("--base-url", default="/", help="Base URL prefix for sidebar links.")
    docs.add_argument("--site-title", default="Documentation", help="HTML page title prefix.")
    docs.add_argument("--openapi-file", default=None, help="Optional openapi.json to copy.")
    docs.set_defaults(handler=_run_build_docs)

    hooks = subparsers.add_parser("hooks", help="Install or verify worktree-safe SpecOps git hooks.")
    hooks.add_argument("action", nargs="?", choices=["install"], default="install")
    hooks.add_argument("--repo", default=".", help="Target repository or worktree path.")
    hooks.add_argument("--check", action="store_true", help="Verify hooks without modifying disk.")
    hooks.add_argument("--json", action="store_true", help="Emit JSON output.")
    hooks.set_defaults(handler=_run_hooks)

    boot = subparsers.add_parser("bootstrap", help="Generate or check polyrepo CI & SpecOps scaffolding.")
    boot.add_argument("--dir", default=".", help="Target repository directory.")
    boot.add_argument("--ci-sha", required=True, help="40-char platform-ci commit SHA.")
    boot.add_argument("--service-name", default="service-api", help="Service name for callers.")
    boot.add_argument("--stack-name", default="ServiceStack", help="CDK stack name.")
    boot.add_argument("--check", action="store_true", help="Verify templates without writing.")
    boot.add_argument("--dry-run", action="store_true", help="Preview writes without mutating disk.")
    boot.add_argument("--force", action="store_true", help="Overwrite existing drifted template files.")
    boot.add_argument("--json", action="store_true", help="Emit JSON output.")
    boot.set_defaults(handler=_run_bootstrap)
