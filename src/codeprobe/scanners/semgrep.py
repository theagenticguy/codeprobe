"""Semgrep scanner with native SARIF output.

Runs ``semgrep scan --sarif --config auto --config p/owasp-top-ten`` and
parses the SARIF output directly — semgrep supports SARIF natively via the
``--sarif`` flag.
"""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path

from codeprobe.sarif import SarifLog, new_run


def run(repo_path: Path, src_dir: str = "src/") -> SarifLog:
    """Run semgrep and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (relative to *repo_path*).

    Returns:
        SarifLog with semgrep findings, or an empty log on failure.
    """
    target = repo_path / src_dir
    cmd = [
        "semgrep",
        "scan",
        "--sarif",
        "--config",
        "auto",
        "--config",
        "p/owasp-top-ten",
        "--quiet",
        str(target),
    ]
    logger.debug("Running semgrep: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("semgrep not found — skipping")
        return SarifLog(runs=[new_run("semgrep")])
    except subprocess.TimeoutExpired:
        logger.warning("semgrep timed out after 300s — skipping")
        return SarifLog(runs=[new_run("semgrep")])

    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("semgrep produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("semgrep")])

    try:
        data = json.loads(stdout)
        return SarifLog.model_validate(data)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse semgrep SARIF output: {}", exc)
        return SarifLog(runs=[new_run("semgrep")])
