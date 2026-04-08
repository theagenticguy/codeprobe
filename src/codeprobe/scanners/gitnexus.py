"""GitNexus code-graph analyzer scanner.

Runs ``npx gitnexus analyze`` in the repository directory. This is not a
SARIF-producing tool — it generates a knowledge graph in ``.gitnexus/``.
The scanner returns an empty SarifLog; the value is in the artifacts
produced on disk.
"""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path

from codeprobe.sarif import SarifLog, new_run


def run(repo_path: Path) -> SarifLog:
    """Run gitnexus analyze and return an empty SARIF log.

    The real output is the ``.gitnexus/`` directory with the code knowledge
    graph. The empty SARIF log is returned for API consistency.

    Args:
        repo_path: Root of the repository to analyze.

    Returns:
        An empty SarifLog (gitnexus produces graph artifacts, not findings).
    """
    cmd = ["npx", "gitnexus", "analyze"]
    logger.debug("Running gitnexus: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
        if result.returncode != 0:
            logger.warning("gitnexus analyze exited with code {}: {}", result.returncode, result.stderr.strip())
        else:
            logger.debug("gitnexus analyze completed successfully")
    except FileNotFoundError:
        logger.warning("npx/gitnexus not found — skipping")
    except subprocess.TimeoutExpired:
        logger.warning("gitnexus analyze timed out after 300s — skipping")

    return SarifLog(runs=[new_run("gitnexus")])
