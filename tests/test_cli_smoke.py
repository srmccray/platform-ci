"""Blackbox frontdoor smoke tests for platform-ci CLI."""

from __future__ import annotations

from _pytest.capture import CaptureFixture

from platform_ci.cli.main import main


def test_cli_version_flag(capsys: CaptureFixture[str]) -> None:
    """Verify `platform-ci --version` exits 0 and prints the package version."""
    code = main(["--version"])
    captured = capsys.readouterr()
    assert code == 0
    assert "platform-ci 0.1.0" in captured.out
