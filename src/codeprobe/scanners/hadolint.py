"""Hadolint Dockerfile linter with native SARIF output.

Finds all Dockerfiles in the repository and runs ``hadolint --format sarif``
on each one. Hadolint supports SARIF natively via the ``--format sarif`` flag.
Results from all Dockerfiles are merged into a single SARIF log.
"""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path

from codeprobe.sarif import SarifLog, merge_sarif, new_run

_DOCKERFILE_NAMES = {"Dockerfile", "Dockerfile.dev", "Dockerfile.prod", "Containerfile"}


def _find_dockerfiles(repo_path: Path) -> list[Path]:
    """Find all Dockerfiles in the repository.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        List of paths to Dockerfile-like files.
    """
    results: list[Path] = []
    for path in repo_path.rglob("*"):
        if path.is_file() and (path.name in _DOCKERFILE_NAMES or path.name.startswith("Dockerfile.")):
            # Skip hidden and vendor directories.
            parts = path.relative_to(repo_path).parts
            if any(p.startswith(".") or p in {"node_modules", "vendor", ".git"} for p in parts):
                continue
            results.append(path)
    return results


def _lint_dockerfile(dockerfile: Path, repo_path: Path) -> SarifLog:
    """Run hadolint on a single Dockerfile and return SARIF results.

    Args:
        dockerfile: Path to the Dockerfile.
        repo_path: Root of the repository (for relative paths).

    Returns:
        SarifLog with lint findings for this Dockerfile.
    """
    cmd = ["hadolint", "--format", "sarif", str(dockerfile)]
    logger.debug("Running hadolint: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("hadolint not found — skipping")
        return SarifLog(runs=[new_run("hadolint")])
    except subprocess.TimeoutExpired:
        logger.warning("hadolint timed out after 300s — skipping")
        return SarifLog(runs=[new_run("hadolint")])

    # hadolint exits non-zero when it finds lint issues -- that's expected.
    stdout = result.stdout.strip()
    if not stdout:
        return SarifLog(runs=[new_run("hadolint")])

    try:
        data = json.loads(stdout)
        return SarifLog.model_validate(data)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse hadolint SARIF output for {}: {}", dockerfile, exc)
        return SarifLog(runs=[new_run("hadolint")])


def run(repo_path: Path) -> SarifLog:
    """Run hadolint on all Dockerfiles and return merged SARIF results.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with Dockerfile lint findings, or an empty log if no
        Dockerfiles are found or hadolint is not available.
    """
    dockerfiles = _find_dockerfiles(repo_path)
    if not dockerfiles:
        logger.debug("No Dockerfiles found in {} — skipping hadolint", repo_path)
        return SarifLog(runs=[new_run("hadolint")])

    logger.debug("Found {} Dockerfile(s) to lint", len(dockerfiles))

    logs = [_lint_dockerfile(dockerfile, repo_path) for dockerfile in dockerfiles]

    merged = merge_sarif(*logs) if logs else SarifLog(runs=[new_run("hadolint")])
    total = sum(len(r.results) for r in merged.runs)
    logger.debug("hadolint found {} issues across {} Dockerfile(s)", total, len(dockerfiles))
    return merged
