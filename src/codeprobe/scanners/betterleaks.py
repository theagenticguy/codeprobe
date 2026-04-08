"""Betterleaks secret scanner with native SARIF output.

Runs ``betterleaks git --no-banner --report-format sarif --report-path <tmpfile>``
and reads the SARIF output from the report file — betterleaks writes SARIF to a
file path specified via ``--report-path``.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from loguru import logger

from codeprobe.sarif import SarifLog, new_run, read_sarif


def run(repo_path: Path) -> SarifLog:
    """Run betterleaks and return SARIF results.

    Args:
        repo_path: Root of the git repository to scan.

    Returns:
        SarifLog with secret-leak findings, or an empty log on failure.
    """
    with tempfile.NamedTemporaryFile(suffix=".sarif", delete=False) as tmp:
        report_path = Path(tmp.name)

    cmd = [
        "betterleaks",
        "git",
        "--no-banner",
        "--report-format",
        "sarif",
        "--report-path",
        str(report_path),
        str(repo_path),
    ]
    logger.debug("Running betterleaks: {}", " ".join(cmd))

    try:
        subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("betterleaks not found — skipping")
        report_path.unlink(missing_ok=True)
        return SarifLog(runs=[new_run("betterleaks")])
    except subprocess.TimeoutExpired:
        logger.warning("betterleaks timed out after 300s — skipping")
        report_path.unlink(missing_ok=True)
        return SarifLog(runs=[new_run("betterleaks")])

    try:
        if report_path.exists() and report_path.stat().st_size > 0:
            sarif_log = read_sarif(report_path)
            logger.debug("betterleaks produced {} runs", len(sarif_log.runs))
            return sarif_log
        logger.debug("betterleaks produced no report file")
        return SarifLog(runs=[new_run("betterleaks")])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to parse betterleaks SARIF output: {}", exc)
        return SarifLog(runs=[new_run("betterleaks")])
    finally:
        report_path.unlink(missing_ok=True)
