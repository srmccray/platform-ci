Feature: Smoke check for sign-in-gated SPAs (TASK-0033)

  Scenario: Gated root passes when it redirects to the sign-in route
    Given a local server whose root answers 302 to /api/v1/auth/resume?return_to=%2F
    When Ops runs `platform-ci smoke-check --spa-expect-redirect /api/v1/auth/resume`
    Then the spa_html check passes and the redirect target was never requested

  Scenario: Gated root fails when it serves the SPA anonymously
    Given a local server whose root answers 200 HTML
    When Ops runs `platform-ci smoke-check --spa-expect-redirect /api/v1/auth/resume`
    Then the command exits 1 reporting "expected redirect to /api/v1/auth/resume, got 200"
