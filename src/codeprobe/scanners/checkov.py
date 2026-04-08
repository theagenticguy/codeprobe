"""Checkov IaC security scanner with native SARIF output.

Runs ``checkov -d <repo_path> -o sarif`` and parses the SARIF output
directly -- checkov supports SARIF natively via the ``-o sarif`` flag.
Scans Terraform, CloudFormation, Docker, Kubernetes, and other IaC files.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from loguru import logger

from codeprobe.sarif import SarifLog, new_run, read_sarif


def run(repo_path: Path) -> SarifLog:
    """Run checkov and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with IaC security findings, or an empty log on failure.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        cmd = [
            "checkov",
            "-d",
            str(repo_path),
            "-o",
            "sarif",
            "--output-file-path",
            tmpdir,
            "--quiet",
            "--compact",
        ]
        logger.debug("Running checkov: {}", " ".join(cmd))

        try:
            subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                cwd=str(repo_path),
            )
        except FileNotFoundError:
            logger.warning("checkov not found — skipping")
            return SarifLog(runs=[new_run("checkov")])
        except subprocess.TimeoutExpired:
            logger.warning("checkov timed out after 300s — skipping")
            return SarifLog(runs=[new_run("checkov")])

        # checkov writes SARIF to results_sarif.sarif inside the output dir.
        sarif_file = Path(tmpdir) / "results_sarif.sarif"
        if not sarif_file.exists():
            logger.debug("checkov produced no SARIF output file")
            return SarifLog(runs=[new_run("checkov")])

        try:
            return read_sarif(sarif_file)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Failed to parse checkov SARIF output: {}", exc)
            return SarifLog(runs=[new_run("checkov")])
