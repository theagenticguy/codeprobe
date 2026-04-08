"""Grype SCA/SBOM vulnerability scanner with native SARIF output.

Runs ``grype dir:<repo_path> --output sarif`` to scan the repository
filesystem for known vulnerabilities in dependencies. Grype supports
SARIF natively via the ``--output sarif`` flag.
"""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path

from codeprobe.sarif import SarifLog, new_run


def run(repo_path: Path) -> SarifLog:
    """Run grype and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with vulnerability findings, or an empty log on failure.
    """
    cmd = ["grype", f"dir:{repo_path}", "--output", "sarif"]
    logger.debug("Running grype: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("grype not found — skipping")
        return SarifLog(runs=[new_run("grype")])
    except subprocess.TimeoutExpired:
        logger.warning("grype timed out after 300s — skipping")
        return SarifLog(runs=[new_run("grype")])

    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("grype produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("grype")])

    try:
        data = json.loads(stdout)
        return SarifLog.model_validate(data)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse grype SARIF output: {}", exc)
        return SarifLog(runs=[new_run("grype")])
