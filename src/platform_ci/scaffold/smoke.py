"""Zero-dependency HTTP smoke checker using Python 3.13 stdlib urllib."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass

HttpFetcher = Callable[[str, float], tuple[int, Mapping[str, str], str]]


@dataclass(frozen=True)
class SmokeResult:
    """Result of a single HTTP smoke endpoint verification."""

    name: str
    url: str
    passed: bool
    status: int = 0
    error: str = ""

    def to_dict(self) -> dict[str, object]:
        """Serialize smoke result to a JSON-compatible dictionary."""
        return {
            "name": self.name,
            "url": self.url,
            "passed": self.passed,
            "status": self.status,
            "error": self.error,
        }


def urllib_fetch(url: str, timeout: float = 5.0) -> tuple[int, Mapping[str, str], str]:
    """Fetch a URL using stdlib urllib.request and return (status, headers, body)."""
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200))
            headers = {k.lower(): v for k, v in resp.headers.items()}
            body = resp.read().decode("utf-8", errors="replace")
            return status, headers, body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return int(exc.code), {k.lower(): v for k, v in exc.headers.items()}, body


def validate_healthz(status: int, body: str, *, require_db: bool = False) -> str | None:
    """Validate /healthz HTTP status and JSON contract."""
    if status != 200:
        return f"Expected HTTP 200, got {status}"
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        return f"Invalid JSON from /healthz: {exc}"
    if not isinstance(payload, Mapping) or payload.get("status") != "ok":
        return "Payload missing status == 'ok'"
    if require_db and not (payload.get("db") == "ok" or payload.get("db_checked") is True):
        return "Payload missing db == 'ok' or db_checked is True"
    return None


def validate_spa_html(status: int, body: str) -> str | None:
    """Validate root HTML shell response."""
    if status != 200:
        return f"Expected HTTP 200, got {status}"
    lowered = body.lower()
    if "<!doctype html" not in lowered and "<html" not in lowered:
        return "Response does not look like an HTML document"
    return None


def validate_jwks(status: int, body: str) -> str | None:
    """Validate /.well-known/jwks.json response."""
    if status != 200:
        return f"Expected HTTP 200, got {status}"
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        return f"Invalid JSON from JWKS: {exc}"
    keys = payload.get("keys") if isinstance(payload, Mapping) else None
    if not isinstance(keys, list) or not keys:
        return "JWKS missing non-empty 'keys' list"
    for entry in keys:
        if not isinstance(entry, Mapping) or not entry.get("kty") or not entry.get("kid"):
            return "JWKS key entry missing 'kty' or 'kid'"
    return None


def validate_oidc_discovery(status: int, body: str) -> str | None:
    """Validate /.well-known/openid-configuration response."""
    if status != 200:
        return f"Expected HTTP 200, got {status}"
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        return f"Invalid JSON from OIDC discovery: {exc}"
    if not isinstance(payload, Mapping):
        return "OIDC discovery payload is not a JSON object"
    required = ("issuer", "jwks_uri", "authorization_endpoint", "token_endpoint")
    missing = [field for field in required if not str(payload.get(field, "")).strip()]
    if missing:
        return f"OIDC discovery missing fields: {', '.join(missing)}"
    return None


def _run_with_retries(
    name: str,
    url: str,
    validator: Callable[[int, str], str | None],
    *,
    retries: int,
    retry_delay: float,
    timeout: float,
    fetcher: HttpFetcher,
) -> SmokeResult:
    last_status = 0
    last_error = "no attempts"
    attempts = max(1, retries)
    for attempt in range(1, attempts + 1):
        try:
            status, _, body = fetcher(url, timeout)
            last_status = status
            err = validator(status, body)
            if err is None:
                return SmokeResult(name=name, url=url, passed=True, status=status)
            last_error = err
        except (OSError, ValueError) as exc:
            last_status = 0
            last_error = str(exc)
        if attempt < attempts and retry_delay > 0:
            time.sleep(retry_delay)
    return SmokeResult(name=name, url=url, passed=False, status=last_status, error=last_error)


def run_smoke_checks(
    base_url: str,
    *,
    check_db: bool = False,
    check_spa: bool = True,
    check_oidc: bool = False,
    retries: int = 3,
    retry_delay: float = 1.0,
    timeout: float = 5.0,
    fetcher: HttpFetcher | None = None,
) -> tuple[bool, list[SmokeResult]]:
    """Run configured HTTP smoke checks against base_url."""
    root = base_url.rstrip("/")
    fetch = fetcher or urllib_fetch
    health_url = f"{root}/healthz?check_db=true" if check_db else f"{root}/healthz"
    specs: list[tuple[str, str, Callable[[int, str], str | None]]] = [
        ("healthz", health_url, lambda s, b: validate_healthz(s, b, require_db=check_db)),
    ]
    if check_spa:
        specs.append(("spa_html", f"{root}/", validate_spa_html))
    if check_oidc:
        specs.append(("jwks", f"{root}/.well-known/jwks.json", validate_jwks))
        specs.append(
            (
                "oidc_discovery",
                f"{root}/.well-known/openid-configuration",
                validate_oidc_discovery,
            )
        )

    results = [
        _run_with_retries(
            name,
            url,
            validator,
            retries=retries,
            retry_delay=retry_delay,
            timeout=timeout,
            fetcher=fetch,
        )
        for name, url, validator in specs
    ]
    return all(item.passed for item in results), results
