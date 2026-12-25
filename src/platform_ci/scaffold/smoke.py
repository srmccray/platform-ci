"""Zero-dependency HTTP smoke checker using Python 3.13 stdlib urllib."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

HttpFetcher = Callable[[str, float], tuple[int, Mapping[str, str], str]]
Validator = Callable[[int, Mapping[str, str], str], str | None]

REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return None  # urllib then raises HTTPError carrying the 3xx response


def urllib_fetch_no_redirect(url: str, timeout: float = 5.0) -> tuple[int, Mapping[str, str], str]:
    """Like urllib_fetch, but return a 3xx response instead of following it."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, method="GET")
    try:
        with opener.open(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200))
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return status, headers, resp.read().decode("utf-8", errors="replace")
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


def validate_spa_redirect(status: int, headers: Mapping[str, str], prefix: str) -> str | None:
    """Validate that a sign-in-gated root redirects to a path starting with prefix."""
    if status not in REDIRECT_STATUSES:
        return f"expected redirect to {prefix}, got {status}"
    location = next((v for k, v in headers.items() if k.lower() == "location"), "")
    if not urlsplit(location).path.startswith(prefix):
        return f"expected redirect to {prefix}, got {location or 'no Location header'}"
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
    validator: Validator,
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
            status, headers, body = fetcher(url, timeout)
            last_status = status
            err = validator(status, headers, body)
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
    spa_expect_redirect: str = "",
    check_oidc: bool = False,
    retries: int = 3,
    retry_delay: float = 1.0,
    timeout: float = 5.0,
    fetcher: HttpFetcher | None = None,
) -> tuple[bool, list[SmokeResult]]:
    """Run configured HTTP smoke checks against base_url.

    With ``spa_expect_redirect`` set, the root check expects a redirect to that path
    prefix (a sign-in-gated SPA) and never follows it.
    """
    root = base_url.rstrip("/")
    fetch = fetcher or urllib_fetch
    health_url = f"{root}/healthz?check_db=true" if check_db else f"{root}/healthz"
    specs: list[tuple[str, str, Validator, HttpFetcher]] = [
        (
            "healthz",
            health_url,
            lambda s, _h, b: validate_healthz(s, b, require_db=check_db),
            fetch,
        ),
    ]
    if check_spa and spa_expect_redirect:
        specs.append(
            (
                "spa_html",
                f"{root}/",
                lambda s, h, _b: validate_spa_redirect(s, h, spa_expect_redirect),
                fetcher or urllib_fetch_no_redirect,
            )
        )
    elif check_spa:
        specs.append(("spa_html", f"{root}/", lambda s, _h, b: validate_spa_html(s, b), fetch))
    if check_oidc:
        specs.append(
            ("jwks", f"{root}/.well-known/jwks.json", lambda s, _h, b: validate_jwks(s, b), fetch)
        )
        specs.append(
            (
                "oidc_discovery",
                f"{root}/.well-known/openid-configuration",
                lambda s, _h, b: validate_oidc_discovery(s, b),
                fetch,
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
            fetcher=spec_fetch,
        )
        for name, url, validator, spec_fetch in specs
    ]
    return all(item.passed for item in results), results
