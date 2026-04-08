"""Ruff linter scanner with native SARIF output.

Runs ``uvx ruff check --output-format sarif`` and parses the SARIF output
directly — ruff supports SARIF natively so no conversion is needed.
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
    """Run ruff check and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (relative to *repo_path*).

    Returns:
        SarifLog with ruff findings, or an empty log on failure.
    """
    target = repo_path / src_dir
    cmd = ["uvx", "ruff", "check", "--output-format", "sarif", str(target)]
    logger.debug("Running ruff: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("ruff not found — skipping")
        return SarifLog(runs=[new_run("ruff")])
    except subprocess.TimeoutExpired:
        logger.warning("ruff timed out after 300s — skipping")
        return SarifLog(runs=[new_run("ruff")])

    # ruff exits non-zero when it finds lint issues — that's expected.
    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("ruff produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("ruff")])

    try:
        data = json.loads(stdout)
        return SarifLog.model_validate(data)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse ruff SARIF output: {}", exc)
        return SarifLog(runs=[new_run("ruff")])
