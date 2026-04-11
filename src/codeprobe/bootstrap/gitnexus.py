"""Bootstrap stage: run GitNexus analysis for code intelligence graph.

Checks for ``gitnexus`` (or ``npx`` as fallback) availability and runs
``npx gitnexus analyze`` to build the structural code graph used by
Claude Code for impact analysis, debugging, and refactoring.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path

from codeprobe.bootstrap import BootstrapStage, StageResult

_GITNEXUS_TIMEOUT = 180  # seconds


def run_gitnexus_stage(repo_path: Path) -> StageResult:
    """Run GitNexus analysis on the target repository.

    Args:
        repo_path: Path to the repository root.

    Returns:
        StageResult indicating what happened.
    """
    if not _has_gitnexus():
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="skipped",
            message="Neither 'gitnexus' nor 'npx' found on PATH. Install Node.js and run: npm install -g gitnexus",
        )

    logger.info("Running GitNexus analysis in {}", repo_path)

    try:
        result = subprocess.run(
            ["npx", "gitnexus", "analyze", "--skip-agents-md"],
            cwd=repo_path,
            timeout=_GITNEXUS_TIMEOUT,
            capture_output=True,
            text=True,
        )
    except subprocess.TimeoutExpired:
        logger.warning("GitNexus analysis timed out after {}s", _GITNEXUS_TIMEOUT)
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="failed",
            message=f"GitNexus timed out after {_GITNEXUS_TIMEOUT}s — run 'npx gitnexus analyze' manually",
        )
    except FileNotFoundError:
        logger.warning("npx not found when attempting to run GitNexus")
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="skipped",
            message="'npx' disappeared from PATH during execution. Ensure Node.js is installed.",
        )

    if result.returncode != 0:
        stderr_summary = (result.stderr or "").strip()[:200]
        logger.warning("GitNexus analysis failed (exit {}): {}", result.returncode, stderr_summary)
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="failed",
            message=f"GitNexus exited with code {result.returncode}: {stderr_summary}",
        )

    gitnexus_dir = repo_path / ".gitnexus"
    created_files = [str(gitnexus_dir)] if gitnexus_dir.is_dir() else []

    logger.info("GitNexus analysis complete")
    return StageResult(
        stage=BootstrapStage.GITNEXUS,
        status="created",
        files=created_files,
        message="GitNexus code intelligence graph generated",
    )


def _has_gitnexus() -> bool:
    """Check whether gitnexus or npx is available on the system PATH."""
    if shutil.which("gitnexus"):
        return True
    return bool(shutil.which("npx"))
