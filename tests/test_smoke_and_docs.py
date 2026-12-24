"""Blackbox, BDD, and Hypothesis tests for platform_ci.scaffold smoke and docs_builder."""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenario, then, when

from platform_ci.cli.main import main
from platform_ci.scaffold import (
    check_zip_budget,
    make_http_v2_event,
    normalize_base_url,
    render_markdown_to_html,
    rewrite_markdown_link,
    run_lambda_smoke,
    run_smoke_checks,
    validate_healthz,
    validate_jwks,
    validate_oidc_discovery,
    validate_spa_html,
    verify_lambda_handler,
)
from platform_ci.scaffold.smoke import urllib_fetch


class _SmokeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/healthz"):
            body = json.dumps({"status": "ok", "db": "ok"}).encode("utf-8")
            self._send(200, "application/json", body)
        elif self.path == "/.well-known/jwks.json":
            body = json.dumps({"keys": [{"kty": "RSA", "kid": "k1"}]}).encode("utf-8")
            self._send(200, "application/json", body)
        elif self.path == "/.well-known/openid-configuration":
            body = json.dumps(
                {
                    "issuer": "https://auth.example",
                    "jwks_uri": "https://auth.example/.well-known/jwks.json",
                    "authorization_endpoint": "https://auth.example/authorize",
                    "token_endpoint": "https://auth.example/token",
                }
            ).encode("utf-8")
            self._send(200, "application/json", body)
        elif self.path == "/fail":
            self._send(503, "text/plain", b"down")
        else:
            self._send(200, "text/html", b"<!doctype html><html><body>OK</body></html>")

    def _send(self, code: int, ctype: str, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return None


@scenario(
    "features/smoke_and_docs.feature",
    "Smoke checker, Lambda smoke verifier, and static docs builder run with pure stdlib",
)
def test_smoke_and_docs_bdd() -> None:
    """Execute BDD scenario for smoke-check, lambda-smoke, and build-docs."""


@bdd_given(
    "a local HTTP test server, an API Gateway v2 handler module, and a docs/ Markdown tree",
    target_fixture="ctx",
)
def given_server_handler_docs(tmp_path: Path) -> dict[str, object]:
    server = HTTPServer(("127.0.0.1", 0), _SmokeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    handler_mod = tmp_path / "sample_lambda.py"
    handler_mod.write_text(
        "import json\n"
        "def handler(event, context):\n"
        "    path = event.get('rawPath', '/')\n"
        "    if path == '/healthz':\n"
        "        return {'statusCode': 200, 'body': json.dumps({'status': 'ok'})}\n"
        "    if path == '/.well-known/jwks.json':\n"
        "        return {'statusCode': 200, 'body': json.dumps({'keys': [{'kty': 'RSA'}]})}\n"
        "    return {'statusCode': 200, 'body': json.dumps({'issuer': 'https://x'})}\n",
        encoding="utf-8",
    )
    zip_file = tmp_path / "bundle.zip"
    zip_file.write_bytes(b"PK\x05\x06" + b"\x00" * 18)

    docs_dir = tmp_path / "docs"
    (docs_dir / "tutorials").mkdir(parents=True)
    (docs_dir / "how-to").mkdir(parents=True)
    (docs_dir / ".specops").mkdir(parents=True)
    (docs_dir / ".specops" / "ignore.md").write_text("# Ignore\n", encoding="utf-8")
    (docs_dir / "index.md").write_text(
        "---\ntitle: Home\n---\n# Home\n\nSee [Guide](tutorials/guide.md#start).\n",
        encoding="utf-8",
    )
    (docs_dir / "tutorials" / "guide.md").write_text(
        "## My Guide!\n\n| Key | Val |\n| --- | --- |\n| a | `b` |\n\n```sh\necho hi\n```\n",
        encoding="utf-8",
    )
    (docs_dir / "how-to" / "run_book.md").write_text("# Run Book\n\nText here.\n", encoding="utf-8")
    (docs_dir / "openapi.json").write_text('{"openapi": "3.1.0"}', encoding="utf-8")
    return {
        "server": server,
        "base_url": f"http://127.0.0.1:{server.server_address[1]}",
        "tmp_path": tmp_path,
        "zip_file": zip_file,
        "docs_dir": docs_dir,
        "out_dir": tmp_path / "site",
    }


@when("Ops runs `platform-ci smoke-check`, `platform-ci lambda-smoke`, and `platform-ci build-docs`")
def when_run_commands(ctx: dict[str, object], capsys: CaptureFixture[str]) -> None:
    tmp_path = ctx["tmp_path"]
    server = ctx["server"]
    assert isinstance(tmp_path, Path) and isinstance(server, HTTPServer)
    sys.path.insert(0, str(tmp_path))
    try:
        ctx["smoke_rc"] = main(
            [
                "smoke-check",
                "--base-url",
                str(ctx["base_url"]),
                "--check-db",
                "--check-oidc",
                "--retries",
                "1",
                "--json",
            ]
        )
        ctx["smoke_json"] = json.loads(capsys.readouterr().out)
        ctx["smoke_fail_rc"] = main(
            [
                "smoke-check",
                "--base-url",
                f"{ctx['base_url']}/fail",
                "--no-spa",
                "--retries",
                "1",
                "--retry-delay",
                "0",
            ]
        )
        capsys.readouterr()
        st_code, hdrs, raw_body = urllib_fetch(f"{ctx['base_url']}/healthz", timeout=2.0)
        assert st_code == 200 and hdrs["content-type"] == "application/json" and '"ok"' in raw_body
        st_err, err_hdrs, err_body = urllib_fetch(f"{ctx['base_url']}/fail", timeout=2.0)
        assert st_err == 503 and err_hdrs["content-type"] == "text/plain" and err_body == "down"

        ctx["lam_rc"] = main(
            [
                "lambda-smoke",
                "--handler-module",
                "sample_lambda:handler",
                "--zip",
                str(ctx["zip_file"]),
                "--check-oidc",
                "--json",
            ]
        )
        ctx["lam_json"] = json.loads(capsys.readouterr().out)

        ctx["docs_rc"] = main(
            [
                "build-docs",
                "--docs-dir",
                str(ctx["docs_dir"]),
                "--out",
                str(ctx["out_dir"]),
                "--base-url",
                "/platform-ci/",
                "--site-title",
                "platform-ci",
            ]
        )
        capsys.readouterr()
    finally:
        sys.path.remove(str(tmp_path))
        server.shutdown()
        server.server_close()


@then("all three commands exit 0 with structured outputs and compiled HTML pages")
def then_verify_outputs(ctx: dict[str, object]) -> None:
    assert ctx["smoke_rc"] == 0
    assert ctx["smoke_fail_rc"] == 1
    base = str(ctx["base_url"])
    assert ctx["smoke_json"] == {
        "passed": True,
        "results": [
            {"name": "healthz", "url": f"{base}/healthz?check_db=true", "passed": True, "status": 200, "error": ""},
            {"name": "spa_html", "url": f"{base}/", "passed": True, "status": 200, "error": ""},
            {"name": "jwks", "url": f"{base}/.well-known/jwks.json", "passed": True, "status": 200, "error": ""},
            {"name": "oidc_discovery", "url": f"{base}/.well-known/openid-configuration", "passed": True, "status": 200, "error": ""},
        ],
    }
    assert ctx["lam_rc"] == 0
    assert ctx["lam_json"] == {
        "passed": True,
        "checks": [
            "Zip size 0.00 MB within 35.00 MB budget",
            "/healthz: HTTP 200 OK",
            "/.well-known/openid-configuration: HTTP 200 OK",
            "/.well-known/jwks.json: HTTP 200 OK",
        ],
    }
    assert ctx["docs_rc"] == 0

    out_dir = ctx["out_dir"]
    assert isinstance(out_dir, Path)
    index_html = (out_dir / "index.html").read_text(encoding="utf-8")
    guide_html = (out_dir / "tutorials" / "guide.html").read_text(encoding="utf-8")
    assert "<title>platform-ci — index</title>" in index_html
    assert "<h2>Tutorials</h2>" in index_html
    assert "<h2>How-To</h2>" in index_html
    assert 'href="/platform-ci/how-to/run_book.html"' in index_html
    assert 'href="/platform-ci/tutorials/guide.html"' in index_html
    assert 'href="tutorials/guide.html#start"' in index_html
    assert '<h2 id="my-guide">My Guide!</h2>' in guide_html
    assert "<table><thead><tr><th>Key</th><th>Val</th></tr></thead><tbody>\n<tr><td>a</td><td><code>b</code></td></tr>\n</tbody></table>" in guide_html
    assert '<pre><code class="language-sh">echo hi</code></pre>' in guide_html
    assert (out_dir / "openapi.json").is_file()
    assert not (out_dir / ".specops").exists()


def test_smoke_validators_and_retries() -> None:
    assert validate_healthz(500, "{}") == "Expected HTTP 200, got 500"
    assert validate_healthz(200, "{bad") is not None
    assert validate_healthz(200, '{"status":"bad"}') == "Payload missing status == 'ok'"
    assert validate_healthz(200, '{"status":"ok","db_checked":true}', require_db=True) is None
    assert validate_healthz(200, '{"status":"ok"}', require_db=True) == "Payload missing db == 'ok' or db_checked is True"
    assert validate_spa_html(404, "<html/>") == "Expected HTTP 200, got 404"
    assert validate_spa_html(200, "plain") == "Response does not look like an HTML document"
    assert validate_jwks(500, "{}") == "Expected HTTP 200, got 500"
    assert validate_jwks(200, "{bad") is not None
    assert validate_jwks(200, '{"keys":[]}') == "JWKS missing non-empty 'keys' list"
    assert validate_jwks(200, '{"keys":[{"kty":"RSA"}]}') == "JWKS key entry missing 'kty' or 'kid'"
    assert validate_oidc_discovery(500, "{}") == "Expected HTTP 200, got 500"
    assert validate_oidc_discovery(200, "{bad") is not None
    assert validate_oidc_discovery(200, '[]') == "OIDC discovery payload is not a JSON object"
    assert validate_oidc_discovery(200, '{"issuer":"x"}') == (
        "OIDC discovery missing fields: jwks_uri, authorization_endpoint, token_endpoint"
    )

    attempts = 0

    def flaky_fetch(url: str, timeout: float) -> tuple[int, dict[str, str], str]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return 503, {}, "unavailable"
        return 200, {}, '{"status": "ok"}'

    ok, results = run_smoke_checks(
        "https://example.test",
        check_spa=False,
        retries=2,
        retry_delay=0.0,
        fetcher=flaky_fetch,
    )
    assert ok is True and attempts == 2 and results[0].status == 200

    def err_fetch(url: str, timeout: float) -> tuple[int, dict[str, str], str]:
        raise OSError("conn refused")

    ok_fail, res_fail = run_smoke_checks(
        "https://example.test", check_spa=False, retries=0, retry_delay=0.0, fetcher=err_fetch
    )
    assert ok_fail is False and res_fail[0].error == "conn refused" and res_fail[0].status == 0


def test_render_markdown_and_lambda_smoke_edge_cases(tmp_path: Path, capsys: CaptureFixture[str]) -> None:
    rendered = render_markdown_to_html(
        "> Quote\n> Two\n\n* A **bold** *it* & `x`\n\n1. One\n\n```\n<tag>\n```\n\nPara line.\n"
    )
    assert rendered == (
        "<blockquote><p>Quote Two</p></blockquote>\n"
        "<ul>\n<li>A <strong>bold</strong> <em>it</em> &amp; <code>x</code></li>\n</ul>\n"
        "<ol>\n<li>One</li>\n</ol>\n"
        "<pre><code>&lt;tag&gt;</code></pre>\n"
        "<p>Para line.</p>"
    )
    assert rewrite_markdown_link("README.md#top") == "index.html#top"
    assert normalize_base_url("/") == "/"

    assert make_http_v2_event("/healthz", query="check_db=true") == {
        "version": "2.0",
        "routeKey": "GET /healthz",
        "rawPath": "/healthz",
        "rawQueryString": "check_db=true",
        "headers": {"accept": "application/json", "host": "localhost"},
        "requestContext": {
            "http": {
                "method": "GET",
                "path": "/healthz",
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
            }
        },
        "isBase64Encoded": False,
    }

    big_zip = tmp_path / "big.zip"
    big_zip.write_bytes(b"0" * 1024)
    ok_zip, size_mb, msg_zip = check_zip_budget(big_zip, max_zip_mb=0.0001)
    assert ok_zip is False and size_mb > 0.0 and "exceeds" in msg_zip

    assert run_lambda_smoke([]) == 1
    assert "FAIL: lambda-smoke\nProvide --handler-module and/or --zip.\n" == capsys.readouterr().err
    assert main(["lambda-smoke", "--zip", str(tmp_path / "missing.zip")]) == 1
    assert "FAIL: lambda-smoke\nZip archive not found:" in capsys.readouterr().err

    ok_mod = tmp_path / "ok_lambda.py"
    ok_mod.write_text("def handler(e, c):\n    return {'statusCode': 200, 'body': '{\"status\":\"ok\"}'}\n", encoding="utf-8")
    bad_mod = tmp_path / "bad_lambda.py"
    bad_mod.write_text("def handler(e, c):\n    return {'statusCode': 500, 'body': '{}'}\n", encoding="utf-8")
    sys.path.insert(0, str(tmp_path))
    try:
        assert run_lambda_smoke(["--handler-module", "ok_lambda", "--check-db"]) == 0
        assert capsys.readouterr().out == "OK: lambda-smoke\n/healthz: HTTP 200 OK\n"
        ok_h, msgs_h = verify_lambda_handler("bad_lambda:handler", check_db=True)
        assert ok_h is False and msgs_h == ["/healthz: expected statusCode 200, got 500"]
        ok_missing, _ = verify_lambda_handler("nonexistent_mod:handler")
        assert ok_missing is False
        bad_json_mod = tmp_path / "bad_json_lambda.py"
        bad_json_mod.write_text("not_callable = 42\ndef handler(e, c):\n    return {'statusCode': 200, 'body': '[]'}\n", encoding="utf-8")
        assert verify_lambda_handler("bad_json_lambda:not_callable") == (False, ["Lambda handler is not callable"])
        assert verify_lambda_handler("bad_json_lambda:handler") == (False, ["/healthz: expected JSON object body"])
    finally:
        sys.path.remove(str(tmp_path))

    empty_docs = tmp_path / "empty_docs"
    empty_docs.mkdir()
    (empty_docs / "page.md").write_text("# Page\n", encoding="utf-8")
    out_empty = tmp_path / "out_empty"
    assert main(["build-docs", "--docs-dir", str(empty_docs), "--out", str(out_empty)]) == 0
    assert "<title>Documentation — page</title>" in (out_empty / "page.html").read_text(encoding="utf-8")
    assert not (out_empty / "openapi.json").exists()
    capsys.readouterr()


@settings(max_examples=25)
@given(
    seg=st.text(alphabet="abcdef01-", min_size=1, max_size=12),
    frag=st.text(alphabet="abcdef", min_size=0, max_size=6),
)
def test_base_url_and_link_rewrite_invariants(seg: str, frag: str) -> None:
    norm = normalize_base_url(seg)
    assert norm.startswith("/") and norm.endswith("/")
    assert norm == f"/{seg}/"

    href = f"guide/{seg}.md" + (f"#{frag}" if frag else "")
    rewritten = rewrite_markdown_link(href)
    assert ".md" not in rewritten
    assert f"guide/{seg}.html" in rewritten
    assert rewrite_markdown_link(f"https://example.com/{seg}.md") == f"https://example.com/{seg}.md"
