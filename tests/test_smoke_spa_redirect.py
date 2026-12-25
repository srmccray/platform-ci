"""Blackbox, BDD, and Hypothesis tests for smoke-check --spa-expect-redirect (TASK-0033)."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import parsers, scenarios, then, when

from platform_ci.cli.main import main
from platform_ci.scaffold import run_smoke_checks, validate_spa_redirect
from platform_ci.scaffold.smoke import REDIRECT_STATUSES, urllib_fetch_no_redirect

PREFIX = "/api/v1/auth/resume"

scenarios("features/smoke_spa_redirect.feature")


def _serve(root_status: int) -> tuple[HTTPServer, list[str]]:
    requested: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requested.append(self.path)
            if self.path.startswith("/healthz"):
                self._send(200, {"Content-Type": "application/json"}, b'{"status": "ok"}')
            elif self.path == "/" and root_status in REDIRECT_STATUSES:
                self._send(root_status, {"Location": f"{PREFIX}?return_to=%2F"}, b"")
            else:
                self._send(200, {"Content-Type": "text/html"}, b"<!doctype html><html></html>")

        def _send(self, code: int, headers: dict[str, str], body: bytes) -> None:
            self.send_response(code)
            for key, value in headers.items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, requested


@pytest.fixture
def ctx() -> Iterator[dict[str, object]]:
    state: dict[str, object] = {}
    yield state
    server = state.get("server")
    if isinstance(server, HTTPServer):
        server.shutdown()
        server.server_close()


@bdd_given(parsers.parse("a local server whose root answers 302 to {location}"))
def gated_server(ctx: dict[str, object]) -> None:
    ctx["server"], ctx["requested"] = _serve(302)


@bdd_given("a local server whose root answers 200 HTML")
def open_server(ctx: dict[str, object]) -> None:
    ctx["server"], ctx["requested"] = _serve(200)


@when("Ops runs `platform-ci smoke-check --spa-expect-redirect /api/v1/auth/resume`")
def run_cli(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    server = ctx["server"]
    assert isinstance(server, HTTPServer)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    args = ["smoke-check", "--base-url", base, "--spa-expect-redirect", PREFIX]
    ctx["rc"] = main([*args, "--retries", "1", "--retry-delay", "0", "--json"])
    ctx["out"] = json.loads(capsys.readouterr().out)


@then("the spa_html check passes and the redirect target was never requested")
def check_pass(ctx: dict[str, object]) -> None:
    assert ctx["rc"] == 0
    out = ctx["out"]
    assert isinstance(out, dict)
    spa = next(r for r in out["results"] if r["name"] == "spa_html")
    assert spa["passed"] is True and spa["status"] == 302
    requested = ctx["requested"]
    assert isinstance(requested, list) and not any(p.startswith(PREFIX) for p in requested)


@then(parsers.parse('the command exits 1 reporting "{message}"'))
def check_fail(ctx: dict[str, object], message: str) -> None:
    assert ctx["rc"] == 1
    out = ctx["out"]
    assert isinstance(out, dict)
    spa = next(r for r in out["results"] if r["name"] == "spa_html")
    assert spa["passed"] is False and spa["error"] == message


def test_without_the_flag_the_root_check_still_expects_html() -> None:
    server, _requested = _serve(200)
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        passed, results = run_smoke_checks(base, retries=1, retry_delay=0)
        assert passed and [r.name for r in results] == ["healthz", "spa_html"]
        _, redirect_results = run_smoke_checks(
            base, spa_expect_redirect=PREFIX, check_spa=False, retries=1, retry_delay=0
        )
        assert [r.name for r in redirect_results] == ["healthz"]
    finally:
        server.shutdown()
        server.server_close()


def test_no_redirect_fetch_returns_the_3xx_response() -> None:
    server, requested = _serve(307)
    try:
        status, headers, _ = urllib_fetch_no_redirect(
            f"http://127.0.0.1:{server.server_address[1]}/", 2.0
        )
        assert status == 307 and headers["location"].startswith(PREFIX)
        assert requested == ["/"]
    finally:
        server.shutdown()
        server.server_close()


def test_missing_location_header_is_reported() -> None:
    assert validate_spa_redirect(302, {}, PREFIX) == (
        f"expected redirect to {PREFIX}, got no Location header"
    )
    assert validate_spa_redirect(302, {"Location": "https://h.example/x"}, PREFIX) == (
        f"expected redirect to {PREFIX}, got https://h.example/x"
    )
    assert (
        validate_spa_redirect(303, {"Location": f"https://h.example{PREFIX}?a=1"}, PREFIX) is None
    )


paths = st.text(alphabet="abcdefghijklmnopqrstuvwxyz/_-%.0123456789", max_size=40)


@given(st.integers(100, 599), st.booleans(), paths, st.booleans())
def test_only_a_redirect_to_the_prefix_passes(
    status: int, to_prefix: bool, tail: str, absolute: bool
) -> None:
    path = f"{PREFIX}{tail}" if to_prefix else f"/{tail}"
    location = f"https://site.example{path}" if absolute else path
    error = validate_spa_redirect(status, {"location": location}, PREFIX)
    expected_pass = status in REDIRECT_STATUSES and path.startswith(PREFIX)
    assert (error is None) == expected_pass
    if error is not None:
        assert error.startswith(f"expected redirect to {PREFIX}, got ")


class _Recorder:
    """A fake fetcher: answers from a table and records every URL it is asked for."""

    def __init__(self, table: dict[str, tuple[int, dict[str, str], str]]) -> None:
        self.table = table
        self.calls: list[str] = []

    def __call__(self, url: str, timeout: float) -> tuple[int, dict[str, str], str]:
        self.calls.append(url)
        answer = self.table.get(url)
        if answer is None:
            raise OSError(f"unreachable {url}")
        return answer


def test_default_retries_are_three_and_errors_are_reported() -> None:
    fake = _Recorder({})
    passed, results = run_smoke_checks("https://svc.example/", retry_delay=0, fetcher=fake)
    assert not passed
    assert fake.calls == ["https://svc.example/healthz"] * 3 + ["https://svc.example/"] * 3
    assert [(r.status, r.error) for r in results] == [
        (0, "unreachable https://svc.example/healthz"),
        (0, "unreachable https://svc.example/"),
    ]


def test_gated_flow_uses_the_injected_fetcher_and_stops_at_the_first_pass() -> None:
    fake = _Recorder(
        {
            "https://svc.example/healthz?check_db=true": (200, {}, '{"status": "ok", "db": "ok"}'),
            "https://svc.example/": (302, {"Location": f"{PREFIX}?return_to=%2F"}, ""),
            "https://svc.example/.well-known/jwks.json": (200, {}, '{"keys": [{"kty": "RSA", "kid": "k"}]}'),
            "https://svc.example/.well-known/openid-configuration": (
                200,
                {},
                '{"issuer": "i", "jwks_uri": "j", "authorization_endpoint": "a", "token_endpoint": "t"}',
            ),
        }
    )
    passed, results = run_smoke_checks(
        "https://svc.example",
        check_db=True,
        check_oidc=True,
        spa_expect_redirect=PREFIX,
        retries=5,
        retry_delay=0,
        fetcher=fake,
    )
    assert passed, [r.to_dict() for r in results]
    assert [r.name for r in results] == ["healthz", "spa_html", "jwks", "oidc_discovery"]
    assert [r.status for r in results] == [200, 302, 200, 200]
    assert len(fake.calls) == 4  # each check passed on its first attempt
    assert all(r.error == "" for r in results)


def test_a_failing_check_retries_then_reports_the_last_status() -> None:
    fake = _Recorder(
        {
            "https://svc.example/healthz": (200, {}, '{"status": "ok"}'),
            "https://svc.example/": (200, {}, "<!doctype html>"),
        }
    )
    passed, results = run_smoke_checks(
        "https://svc.example", spa_expect_redirect=PREFIX, retries=2, retry_delay=0, fetcher=fake
    )
    assert not passed
    assert fake.calls.count("https://svc.example/") == 2
    spa = results[1]
    assert (spa.passed, spa.status, spa.error) == (False, 200, f"expected redirect to {PREFIX}, got 200")


def test_no_redirect_fetch_returns_plain_and_error_responses() -> None:
    server, requested = _serve(200)
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        status, headers, body = urllib_fetch_no_redirect(f"{base}/healthz")
        assert (status, headers["content-type"], body) == (200, "application/json", '{"status": "ok"}')
        assert requested == ["/healthz"]
    finally:
        server.shutdown()
        server.server_close()
