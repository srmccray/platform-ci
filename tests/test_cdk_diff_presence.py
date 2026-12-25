"""PR replacement gate refuses cdk diffs that never ran (TASK-0024)."""

from __future__ import annotations

import re
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import CaptureFixture
from pytest_bdd import given as bdd_given
from pytest_bdd import scenarios, then, when

from platform_ci.aws_preflight import check_cdk_diff_present, detect_cdk_diff_replacements
from platform_ci.cli.main import main

scenarios("features/cdk_diff_presence.feature")

ROOT = Path.cwd().parent if Path.cwd().name == "mutants" else Path.cwd()
APP_REQUIRED = "--app is required either in command-line, in cdk.json or in ~/.cdk.json\n"


@bdd_given(
    'a cdk diff file containing only "--app is required either in command-line, in cdk.json '
    'or in ~/.cdk.json"',
    target_fixture="diffs",
)
def given_diffs(tmp_path: Path) -> dict[str, Path]:
    failed = tmp_path / "failed.diff"
    failed.write_text(APP_REQUIRED, encoding="utf-8")
    clean = tmp_path / "clean.diff"
    clean.write_text("Stack MyStack\nThere were no differences\n", encoding="utf-8")
    return {"failed": failed, "clean": clean}


@when(
    "Ops runs platform-ci aws-preflight --check-diff-file <file> --fail-on-replacement",
    target_fixture="outcome",
)
def when_preflight(diffs: dict[str, Path], capsys: CaptureFixture[str]) -> dict[str, object]:
    out: dict[str, object] = {}
    for name, path in diffs.items():
        out[name] = main(["aws-preflight", "--check-diff-file", str(path), "--fail-on-replacement", "--json"])
        out[f"{name}_text"] = capsys.readouterr()
    return out


@then("the command exits 1 with a cdk-diff-missing finding")
def then_failed(outcome: dict[str, object]) -> None:
    assert outcome["failed"] == 1
    assert "cdk-diff-missing" in str(outcome["failed_text"])
    assert "cdk diff did not run" in str(outcome["failed_text"])


@then('a diff with "Stack MyStack" followed by "There were no differences" exits 0')
def then_clean(outcome: dict[str, object]) -> None:
    assert outcome["clean"] == 0


@bdd_given("reusable-deploy-serverless.yml", target_fixture="workflow")
def given_workflow() -> str:
    return (ROOT / ".github" / "workflows" / "reusable-deploy-serverless.yml").read_text(encoding="utf-8")


@when("inspecting the pr-aws-preflight cdk diff step", target_fixture="diff_step")
def when_inspect(workflow: str) -> str:
    start = workflow.index("Run CDK diff and IAM simulation preflight")
    return workflow[start : workflow.index("uv run platform-ci aws-preflight", start)]


@then("cdk diff runs inside inputs.infra-dir and a non-zero cdk exit fails the step")
def then_step(diff_step: str) -> None:
    assert '(cd "${{ inputs.infra-dir }}" && npx cdk diff' in diff_step
    assert "npx --prefix" not in diff_step
    assert not re.search(r"cdk diff[^\n]*\|\| true", diff_step)
    assert 'exit "$DIFF_RC"' in diff_step


lines = st.lists(
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz []~+-:()", max_size=40), max_size=8
)


@settings(max_examples=100)
@given(lines)
def test_diff_presence_is_exactly_a_stack_header(body: list[str]) -> None:
    text = "\n".join(body)
    has_header = any(line.startswith("Stack ") for line in text.splitlines())
    findings = check_cdk_diff_present(text)
    assert (findings == []) is has_header
    assert all(f.check == "cdk-diff-missing" and f.severity == "error" for f in findings)


@settings(max_examples=100)
@given(lines)
def test_stack_header_never_adds_replacement_findings(body: list[str]) -> None:
    text = "\n".join(body)
    assert len(detect_cdk_diff_replacements("Stack X\n" + text)) == len(detect_cdk_diff_replacements(text))
    assert check_cdk_diff_present("Stack X\n" + text) == []
