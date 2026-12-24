"""AWS deployment preflight: cdk diff replacement detector and lazy-boto3 IAM simulator."""

from platform_ci.aws_preflight.iam_and_diff import (
    REQUIRED_DEPLOY_ACTIONS,
    IamSimulatorClient,
    SimulationReport,
    check_cdk_diff_present,
    default_action_resources,
    detect_cdk_diff_replacements,
    evaluate_simulation_results,
    parse_account_from_role_arn,
    simulate_deploy_role,
)

__all__ = [
    "REQUIRED_DEPLOY_ACTIONS",
    "IamSimulatorClient",
    "SimulationReport",
    "check_cdk_diff_present",
    "default_action_resources",
    "detect_cdk_diff_replacements",
    "evaluate_simulation_results",
    "parse_account_from_role_arn",
    "simulate_deploy_role",
]
