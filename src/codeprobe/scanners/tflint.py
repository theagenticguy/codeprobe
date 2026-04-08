"""TFLint Terraform linter with native SARIF output.

Runs ``tflint --format=sarif`` in the repository directory and parses the
SARIF output directly -- tflint supports SARIF natively via the
``--format=sarif`` flag.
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
    """Run tflint and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with Terraform lint findings, or an empty log on failure.
    """
    cmd = ["tflint", "--format=sarif", "--recursive"]
    logger.debug("Running tflint: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("tflint not found — skipping")
        return SarifLog(runs=[new_run("tflint")])
    except subprocess.TimeoutExpired:
        logger.warning("tflint timed out after 300s — skipping")
        return SarifLog(runs=[new_run("tflint")])

    # tflint exits non-zero when it finds lint issues -- that's expected.
    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("tflint produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("tflint")])

    try:
        data = json.loads(stdout)
        return SarifLog.model_validate(data)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse tflint SARIF output: {}", exc)
        return SarifLog(runs=[new_run("tflint")])
