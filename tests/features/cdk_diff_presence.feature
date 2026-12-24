Feature: PR replacement gate refuses cdk diffs that never ran (TASK-0024)

  Scenario: A diff file without any stack section fails the replacement gate
    Given a cdk diff file containing only "--app is required either in command-line, in cdk.json or in ~/.cdk.json"
    When Ops runs platform-ci aws-preflight --check-diff-file <file> --fail-on-replacement
    Then the command exits 1 with a cdk-diff-missing finding
    And a diff with "Stack MyStack" followed by "There were no differences" exits 0

  Scenario: The reusable preflight diffs from the infra directory and surfaces cdk errors
    Given reusable-deploy-serverless.yml
    When inspecting the pr-aws-preflight cdk diff step
    Then cdk diff runs inside inputs.infra-dir and a non-zero cdk exit fails the step
