"""OSV-Scanner vulnerability scanner with native SARIF output.

Runs ``osv-scanner scan --format sarif --lockfile <repo_path>/uv.lock``
and parses the SARIF output from stdout — osv-scanner supports SARIF
natively via the ``--format sarif`` flag.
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
    """Run osv-scanner and return SARIF results.

    Args:
        repo_path: Root of the repository to scan (must contain ``uv.lock``).

    Returns:
        SarifLog with vulnerability findings, or an empty log on failure.
    """
    lockfile = repo_path / "uv.lock"
    if not lockfile.exists():
        logger.debug("No uv.lock found at {} — skipping osv-scanner", lockfile)
        return SarifLog(runs=[new_run("osv-scanner")])

    cmd = [
        "osv-scanner",
        "scan",
        "--format",
        "sarif",
        "--lockfile",
        str(lockfile),
    ]
    logger.debug("Running osv-scanner: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("osv-scanner not found — skipping")
        return SarifLog(runs=[new_run("osv-scanner")])
    except subprocess.TimeoutExpired:
        logger.warning("osv-scanner timed out after 300s — skipping")
        return SarifLog(runs=[new_run("osv-scanner")])

    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("osv-scanner produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("osv-scanner")])

    try:
        data = json.loads(stdout)
        return SarifLog.model_validate(data)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse osv-scanner SARIF output: {}", exc)
        return SarifLog(runs=[new_run("osv-scanner")])
