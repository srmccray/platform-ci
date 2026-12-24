"""Standalone stdlib-only Lambda container & zip smoke harness (no platform_ci imports)."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

DEFAULT_MAX_ZIP_MB = 35.0


def check_zip_budget(zip_path: Path, max_zip_mb: float = DEFAULT_MAX_ZIP_MB) -> tuple[bool, float, str]:
    """Verify a Lambda deployment zip archive exists and fits within max_zip_mb."""
    if not zip_path.is_file():
        return False, 0.0, f"Zip archive not found: {zip_path}"
    size_mb = zip_path.stat().st_size / (1024.0 * 1024.0)
    if size_mb > max_zip_mb:
        return False, size_mb, f"Zip size {size_mb:.2f} MB exceeds {max_zip_mb:.2f} MB budget"
    return True, size_mb, f"Zip size {size_mb:.2f} MB within {max_zip_mb:.2f} MB budget"


def make_http_v2_event(path: str, method: str = "GET", query: str = "") -> dict[str, object]:
    """Construct a minimal AWS API Gateway HTTP API v2.0 Lambda event."""
    return {
        "version": "2.0",
        "routeKey": f"{method} {path}",
        "rawPath": path,
        "rawQueryString": query,
        "headers": {"accept": "application/json", "host": "localhost"},
        "requestContext": {
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
            }
        },
        "isBase64Encoded": False,
    }


def _load_handler(
    handler_spec: str,
    *,
    env_overrides: Sequence[str] = (),
    default_test_env: bool = False,
) -> object:
    if default_test_env:
        os.environ["APP_ENV"] = "test"
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
    for item in env_overrides:
        if "=" in item:
            key, val = item.split("=", 1)
            if key.strip():
                os.environ[key.strip()] = val

    task_root = os.environ.get("LAMBDA_TASK_ROOT", "").strip()
    cwd = os.getcwd()
    for candidate in (
        task_root,
        str(Path(task_root) / "src") if task_root else "",
        cwd,
        str(Path(cwd) / "src"),
    ):
        if candidate and candidate not in sys.path:
            sys.path.insert(0, candidate)

    mod_name, _, attr = handler_spec.partition(":")
    attr_name = attr or "handler"
    mod = importlib.import_module(mod_name)
    return getattr(mod, attr_name)


def _invoke_and_check(
    handler: object,
    path: str,
    *,
    query: str = "",
) -> tuple[bool, str]:
    if not callable(handler):
        return False, "Lambda handler is not callable"
    event = make_http_v2_event(path, query=query)
    resp = handler(event, {})
    if not isinstance(resp, Mapping):
        return False, f"{path}: handler returned non-mapping {type(resp).__name__}"
    status = resp.get("statusCode")
    if status != 200:
        return False, f"{path}: expected statusCode 200, got {status}"
    body = str(resp.get("body", ""))
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError as exc:
        return False, f"{path}: invalid JSON body ({exc})"
    if not isinstance(parsed, Mapping):
        return False, f"{path}: expected JSON object body"
    return True, f"{path}: HTTP 200 OK"


def verify_lambda_handler(
    handler_spec: str,
    *,
    check_db: bool = False,
    check_oidc: bool = False,
    env_overrides: Sequence[str] = (),
    default_test_env: bool = False,
) -> tuple[bool, list[str]]:
    """Invoke a Lambda handler offline for /healthz and optional OIDC endpoints."""
    prev_env = dict(os.environ)
    try:
        try:
            handler = _load_handler(
                handler_spec,
                env_overrides=env_overrides,
                default_test_env=default_test_env,
            )
        except (ImportError, AttributeError, ValueError) as exc:
            return False, [f"Failed to import handler '{handler_spec}': {exc}"]

        messages: list[str] = []
        ok, msg = _invoke_and_check(handler, "/healthz", query="check_db=true" if check_db else "")
        messages.append(msg)
        if not ok:
            return False, messages

        if check_oidc:
            for oidc_path in ("/.well-known/openid-configuration", "/.well-known/jwks.json"):
                ok_oidc, msg_oidc = _invoke_and_check(handler, oidc_path)
                messages.append(msg_oidc)
                if not ok_oidc:
                    return False, messages
        return True, messages
    finally:
        os.environ.clear()
        os.environ.update(prev_env)


def run_lambda_smoke(argv: Sequence[str] | None = None) -> int:
    """Standalone CLI entrypoint for offline Lambda handler and zip verification."""
    parser = argparse.ArgumentParser(prog="lambda-smoke", description="Offline Lambda smoke verifier.")
    parser.add_argument("--handler-module", "--handler", dest="handler_module", default=None)
    parser.add_argument("--zip", dest="zip_path", default=None)
    parser.add_argument("--max-zip-mb", type=float, default=DEFAULT_MAX_ZIP_MB)
    parser.add_argument("--check-db", action="store_true")
    parser.add_argument("--check-oidc", action="store_true")
    parser.add_argument("--default-test-env", action="store_true")
    parser.add_argument("--env", action="append", default=[])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    passed = True
    checks: list[str] = []
    if args.zip_path:
        zip_ok, _, zip_msg = check_zip_budget(Path(args.zip_path), args.max_zip_mb)
        checks.append(zip_msg)
        passed = passed and zip_ok
    if args.handler_module:
        h_ok, h_msgs = verify_lambda_handler(
            args.handler_module,
            check_db=args.check_db,
            check_oidc=args.check_oidc,
            env_overrides=args.env,
            default_test_env=args.default_test_env,
        )
        checks.extend(h_msgs)
        passed = passed and h_ok
    if not args.zip_path and not args.handler_module:
        passed = False
        checks.append("Provide --handler-module and/or --zip.")

    if args.json:
        sys.stdout.write(json.dumps({"passed": passed, "checks": checks}, indent=2) + "\n")
    else:
        status = "OK" if passed else "FAIL"
        stream = sys.stdout if passed else sys.stderr
        stream.write(f"{status}: lambda-smoke\n" + "\n".join(checks) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(run_lambda_smoke())
