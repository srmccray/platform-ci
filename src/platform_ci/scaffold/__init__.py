"""Zero-dependency smoke checks, static Diataxis docs builder, hooks, and bootstrap."""

from platform_ci.scaffold.docs_builder import (
    build_static_site,
    normalize_base_url,
    render_markdown_to_html,
    rewrite_markdown_link,
)
from platform_ci.scaffold.lambda_smoke import (
    DEFAULT_MAX_ZIP_MB,
    check_zip_budget,
    make_http_v2_event,
    run_lambda_smoke,
    verify_lambda_handler,
)
from platform_ci.scaffold.smoke import (
    HttpFetcher,
    SmokeResult,
    run_smoke_checks,
    validate_healthz,
    validate_jwks,
    validate_oidc_discovery,
    validate_spa_html,
)

__all__ = [
    "DEFAULT_MAX_ZIP_MB",
    "HttpFetcher",
    "SmokeResult",
    "build_static_site",
    "check_zip_budget",
    "make_http_v2_event",
    "normalize_base_url",
    "render_markdown_to_html",
    "rewrite_markdown_link",
    "run_lambda_smoke",
    "run_smoke_checks",
    "validate_healthz",
    "validate_jwks",
    "validate_oidc_discovery",
    "validate_spa_html",
    "verify_lambda_handler",
]
