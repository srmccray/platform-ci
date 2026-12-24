"""SpecOps PMaC graph verification, active-task gate, mutation gate, and branch protection."""

from platform_ci.specops_guard.graph_and_gate import (
    check_specops_graph,
    collect_adr_ids,
    evaluate_active_task_gate,
    extract_specops_tasks,
    load_personas,
)

__all__ = [
    "check_specops_graph",
    "collect_adr_ids",
    "evaluate_active_task_gate",
    "extract_specops_tasks",
    "load_personas",
]
