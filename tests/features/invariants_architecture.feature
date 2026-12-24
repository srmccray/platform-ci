Feature: File length limits, DDD AST purity, and bounded-context DAG enforcement
  As Robin
  I want file length limits, domain purity, and bounded-context DAG rules enforced
  So that architecture rot and infrastructure coupling are caught immediately

  Scenario: File length, DDD purity, and BC DAG domain checks detect violations
    Given a repository with a 505-line file, a domain.py importing sqlalchemy, and a core module importing a sibling BC
    When Robin runs the invariants domain checks
    Then structured Finding objects are returned for each violation while grandfathered files are skipped
