"""TASK-0035: the deploy's static sync step, run for real against a stub aws CLI."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

_WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/reusable-deploy-serverless.yml"
_STEP = "      - name: Sync static assets to S3 with two-tier caching"
_IMMUTABLE = "public,max-age=31536000,immutable"
_V050_SYNC = ["s3", "sync", "dist/", "s3://site-bucket/", "--delete", "--exclude", "index.html"]
_V050_INDEX = [
    "s3",
    "cp",
    "dist/index.html",
    "s3://site-bucket/index.html",
    "--cache-control",
    "public,max-age=300",
]
_STUB = (
    '#!/usr/bin/env bash\n{ for a in "$@"; do printf "%s\\x1f" "$a"; done; echo; } >> "$AWS_LOG"\n'
)


def _sync_script() -> str:
    lines = _WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = lines.index(_STEP)
    run = next(i for i in range(start, len(lines)) if lines[i].strip() == "run: |")
    body: list[str] = []
    for line in lines[run + 1 :]:
        if not line.startswith(" " * 10):
            break
        body.append(line[10:])
    script = "\n".join(body)
    script = script.replace("${{ steps.stack.outputs.bucket }}", "site-bucket")
    script = script.replace("${{ inputs.static-exclude-args }}", "")
    assert "${{" not in script, "every expression in the step is substituted"
    return script


def _run(tmp: Path, revalidate: str) -> list[list[str]]:
    bin_dir = tmp / "bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / "aws"
    stub.write_text(_STUB, encoding="utf-8")
    stub.chmod(0o755)
    site = tmp / "site"
    (site / "dist/icons").mkdir(parents=True, exist_ok=True)
    (site / "dist/icons/a.png").write_text("x", encoding="utf-8")
    # A match in the working directory: shell globbing would turn "icons/*" into "icons/a.png".
    (site / "icons").mkdir(exist_ok=True)
    (site / "icons/a.png").write_text("x", encoding="utf-8")
    log = tmp / "aws.log"
    log.unlink(missing_ok=True)
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "AWS_LOG": str(log),
        "STATIC_DIR": "dist",
        "STATIC_BUILD_CMD": "",
        "STATIC_REVALIDATE_PATHS": revalidate,
    }
    subprocess.run(["bash", "-eo", "pipefail", "-c", _sync_script()], cwd=site, env=env, check=True)
    return [line.split("\x1f")[:-1] for line in log.read_text(encoding="utf-8").splitlines()]


def test_named_files_revalidate(tmp_path: Path) -> None:
    calls = _run(tmp_path, "sw.js manifest.webmanifest icons/*")
    sync, *uploads, index = calls
    assert sync[: len(_V050_SYNC)] == _V050_SYNC
    for path in ("sw.js", "manifest.webmanifest", "icons/*"):
        assert ["--exclude", path] == sync[sync.index(path) - 1 : sync.index(path) + 1]
    assert sync[-2:] == ["--cache-control", _IMMUTABLE]
    assert uploads == [
        [
            "s3",
            "cp",
            "dist/",
            "s3://site-bucket/",
            "--recursive",
            "--exclude",
            "*",
            "--include",
            p,
            "--cache-control",
            "no-cache",
        ]
        for p in ("sw.js", "manifest.webmanifest", "icons/*")
    ]
    assert index == _V050_INDEX


def test_default_unchanged(tmp_path: Path) -> None:
    assert _run(tmp_path, "") == [[*_V050_SYNC, "--cache-control", _IMMUTABLE], _V050_INDEX]


_SAFE = st.from_regex(r"[a-z]{1,8}(/[a-z]{1,8})?(\.[a-z]{2,4}|/\*)?", fullmatch=True)


@settings(max_examples=25, deadline=None)
@given(st.lists(_SAFE, max_size=4, unique=True))
def test_every_path_is_excluded_once_and_revalidated_once(
    tmp_path_factory, paths: list[str]
) -> None:
    calls = _run(tmp_path_factory.mktemp("rv"), " ".join(paths))
    sync = calls[0]
    no_cache = [c for c in calls if c[-1] == "no-cache"]
    excluded = [sync[i + 1] for i, a in enumerate(sync) if a == "--exclude"]
    assert excluded == ["index.html", *paths]
    assert [c[c.index("--include") + 1] for c in no_cache] == paths
    assert calls[-1] == _V050_INDEX
