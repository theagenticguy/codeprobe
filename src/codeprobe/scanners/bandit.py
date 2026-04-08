"""Bandit security scanner with native SARIF output.

Runs ``uv run bandit -c pyproject.toml -r <src_dir> -f sarif --exit-zero``
and parses the SARIF output directly — bandit supports SARIF natively via
the ``-f sarif`` flag (requires the ``bandit[sarif]`` extra).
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
    """Run bandit and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (relative to *repo_path*).

    Returns:
        SarifLog with bandit security findings, or an empty log on failure.
    """
    target = repo_path / src_dir
    cmd = [
        "uv",
        "run",
        "bandit",
        "-c",
        "pyproject.toml",
        "-r",
        str(target),
        "-f",
        "sarif",
        "--exit-zero",
    ]
    logger.debug("Running bandit: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("bandit not found — skipping")
        return SarifLog(runs=[new_run("bandit")])
    except subprocess.TimeoutExpired:
        logger.warning("bandit timed out after 300s — skipping")
        return SarifLog(runs=[new_run("bandit")])

    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("bandit produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("bandit")])

    try:
        data = json.loads(stdout)
        return SarifLog.model_validate(data)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse bandit SARIF output: {}", exc)
        return SarifLog(runs=[new_run("bandit")])
