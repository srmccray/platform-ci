"""Supply-chain checks for GitHub Actions SHAs, container digests, and Dockerfile hashes."""

from __future__ import annotations

import re
from pathlib import Path

from platform_ci.core import Finding

_ACTION_SHA_RE = re.compile(r"@[0-9a-f]{40}(?:\s|$|#)")
_DOCKER_DIGEST_RE = re.compile(r"@sha256:[0-9a-f]{64}(?:\s|$)")
_USES_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^'\"#\s]+)['\"]?")
_VERSION_LATEST_RE = re.compile(r"^\s*version:\s*['\"]?latest['\"]?\s*(?:#.*)?$", re.IGNORECASE)
_DOCKER_FROM_RE = re.compile(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", re.IGNORECASE)
_DOCKER_COPY_FROM_RE = re.compile(r"^\s*COPY\s+.*--from=(\S+)", re.IGNORECASE)
_WF_IMAGE_RE = re.compile(r"^\s*(?:-\s*)?image:\s*['\"]?([^'\"#\s]+)['\"]?")
_DOCKER_RUN_IMG_RE = re.compile(
    r"^\s*(?:-\s*)?([a-z0-9._/-]+:[a-z0-9._-]+(?:@sha256:[0-9a-f]+)?)\s+image\b",
    re.IGNORECASE,
)
_GIT_URL_SHA_RE = re.compile(r"@[0-9a-f]{40}(?:[#\s'\"]|$)")


def is_sha_pinned_action(action_ref: str) -> bool:
    """Return True if an Action reference uses a 40-char hex SHA, local ./ path, or digest."""
    ref = action_ref.strip()
    if not ref:
        return False
    if ref.startswith("./"):
        return True
    if ref.startswith("docker://"):
        return bool(_DOCKER_DIGEST_RE.search(ref))
    return bool(_ACTION_SHA_RE.search(ref))


def is_digest_pinned_image(image_ref: str) -> bool:
    """Return True if a container image reference includes an immutable @sha256 digest."""
    return bool(_DOCKER_DIGEST_RE.search(image_ref.strip()))


def workflow_and_action_yaml_files(repo_root: Path) -> list[Path]:
    """Return sorted workflow and composite action YAML files across .github/ and actions/."""
    files: list[Path] = []
    wf_dir = repo_root / ".github" / "workflows"
    if wf_dir.is_dir():
        files.extend(sorted(wf_dir.glob("*.yml")))
        files.extend(sorted(wf_dir.glob("*.yaml")))
    for actions_dir in (repo_root / ".github" / "actions", repo_root / "actions"):
        if actions_dir.is_dir():
            files.extend(sorted(actions_dir.rglob("*.yml")))
            files.extend(sorted(actions_dir.rglob("*.yaml")))
    return sorted(set(files), key=lambda p: p.as_posix())


def find_unpinned_github_actions(repo_root: Path) -> list[Finding]:
    """Check all workflow and composite action YAML files for 40-char SHA uses."""
    findings: list[Finding] = []
    for wf in workflow_and_action_yaml_files(repo_root):
        rel = wf.relative_to(repo_root).as_posix()
        for line_no, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            m_uses = _USES_RE.match(line)
            if m_uses and not is_sha_pinned_action(m_uses.group(1)):
                ref = m_uses.group(1)
                findings.append(
                    Finding(
                        check="actions-sha",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message=f"Unpinned Action '{ref}' (need 40-char SHA)",
                    )
                )
            if _VERSION_LATEST_RE.match(line):
                findings.append(
                    Finding(
                        check="actions-sha",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message="Floating version 'latest' is forbidden",
                    )
                )
    return findings


def _check_dockerfile(dockerfile: Path) -> list[Finding]:
    findings: list[Finding] = []
    stages: set[str] = set()
    text = dockerfile.read_text(encoding="utf-8")
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("#"):
            continue
        m_from = _DOCKER_FROM_RE.match(line)
        if m_from:
            if not is_digest_pinned_image(m_from.group(1)):
                findings.append(
                    Finding(
                        check="container-digest",
                        severity="error",
                        path="Dockerfile",
                        line=line_no,
                        message=f"Unpinned base image '{m_from.group(1)}'",
                    )
                )
            m_as = re.search(r"\bAS\s+(\S+)", line, re.IGNORECASE)
            if m_as:
                stages.add(m_as.group(1).lower())
        m_copy = _DOCKER_COPY_FROM_RE.match(line)
        if m_copy:
            src = m_copy.group(1)
            if src.lower() not in stages and not is_digest_pinned_image(src):
                findings.append(
                    Finding(
                        check="container-digest",
                        severity="error",
                        path="Dockerfile",
                        line=line_no,
                        message=f"Unpinned COPY --from '{src}'",
                    )
                )
    if "--no-hashes" in text:
        findings.append(
            Finding(
                check="wheel-hashes",
                severity="error",
                path="Dockerfile",
                message="'--no-hashes' is forbidden; keep wheel hashes",
            )
        )
    joined = text.replace("\\\n", " ")
    for cmd in re.split(r"&&|;|\n", joined):
        if "uv pip install" not in cmd:
            continue
        if "git+https://" in cmd:
            if not _GIT_URL_SHA_RE.search(cmd) or "--no-deps" not in cmd:
                findings.append(
                    Finding(
                        check="wheel-hashes",
                        severity="error",
                        path="Dockerfile",
                        message="Git 'uv pip install' must pin a 40-char SHA and pass '--no-deps'",
                    )
                )
        elif not _is_local_no_deps_install(cmd) and "--require-hashes" not in cmd:
            findings.append(
                Finding(
                    check="wheel-hashes",
                    severity="error",
                    path="Dockerfile",
                    message="PyPI 'uv pip install' must pass '--require-hashes'",
                )
            )
    return findings


def _is_local_no_deps_install(cmd: str) -> bool:
    """Return True for `uv pip install --no-deps ./local/path` workspace installs."""
    tokens = cmd.replace('"', "").replace("'", "").split()
    try:
        idx = tokens.index("uv")
    except ValueError:
        return False
    args = tokens[idx + 3 :] if tokens[idx : idx + 3] == ["uv", "pip", "install"] else []
    if not args or "--no-deps" not in args:
        return False
    if "-r" in args or "--requirement" in args:
        return False
    positional: list[str] = []
    skip_next = False
    value_flags = {"--python", "--target", "-t", "--prefix", "--index-url", "--find-links"}
    for tok in args:
        if skip_next:
            skip_next = False
            continue
        if tok in value_flags:
            skip_next = True
            continue
        if tok.startswith("-"):
            continue
        positional.append(tok)
    return bool(positional) and all(p.startswith(("./", "/")) for p in positional)


def find_unpinned_docker_images(repo_root: Path) -> list[Finding]:
    """Check Dockerfile, workflows, and compose files for @sha256 digests and wheel hashes."""
    findings: list[Finding] = []
    dockerfile = repo_root / "Dockerfile"
    if dockerfile.is_file():
        findings.extend(_check_dockerfile(dockerfile))

    for wf in workflow_and_action_yaml_files(repo_root):
        rel = wf.relative_to(repo_root).as_posix()
        for line_no, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            m_img = _WF_IMAGE_RE.match(line)
            if m_img and not is_digest_pinned_image(m_img.group(1)):
                findings.append(
                    Finding(
                        check="container-digest",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message=f"Unpinned service image '{m_img.group(1)}'",
                    )
                )
            m_run = _DOCKER_RUN_IMG_RE.match(line)
            if m_run and not is_digest_pinned_image(m_run.group(1)):
                findings.append(
                    Finding(
                        check="container-digest",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message=f"Unpinned docker image '{m_run.group(1)}'",
                    )
                )

    compose_files = sorted(
        list(repo_root.glob("*compose*.yml")) + list(repo_root.glob("*compose*.yaml")),
        key=lambda p: p.as_posix(),
    )
    for compose in compose_files:
        rel = compose.relative_to(repo_root).as_posix()
        for line_no, line in enumerate(compose.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            m_img = _WF_IMAGE_RE.match(line)
            if m_img and not is_digest_pinned_image(m_img.group(1)):
                findings.append(
                    Finding(
                        check="container-digest",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message=f"Unpinned compose image '{m_img.group(1)}'",
                    )
                )
    return findings
