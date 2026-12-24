Feature: SpecOps PMaC graph verification and active Refined task gate

  Scenario: SpecOps graph and active-task gate validate bidirectional links and commit trailers
    Given a repository with complete PMaC links and non-docs changes
    When Robin runs check_specops_graph and evaluate_active_task_gate
    Then docs-only changes or Refined SpecOps-Task trailers pass while missing or non-Refined task trailers fail
