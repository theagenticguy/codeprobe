"""Trivy vulnerability and IaC misconfiguration scanner with native SARIF output.

Runs ``trivy fs --format sarif`` against the repository to detect
vulnerabilities in dependencies and IaC misconfigurations. Trivy supports
SARIF natively via the ``--format sarif`` flag.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from loguru import logger

from codeprobe.sarif import SarifLog, new_run, read_sarif


def run(repo_path: Path) -> SarifLog:
    """Run trivy filesystem scan and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with vulnerability/misconfiguration findings, or an empty
        log on failure.
    """
    with tempfile.NamedTemporaryFile(suffix=".sarif", delete=False) as tmp:
        sarif_path = tmp.name

    cmd = [
        "trivy",
        "fs",
        "--format",
        "sarif",
        "--output",
        sarif_path,
        "--scanners",
        "vuln,misconfig",
        str(repo_path),
    ]
    logger.debug("Running trivy: {}", " ".join(cmd))

    sarif_file = Path(sarif_path)

    try:
        subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("trivy not found — skipping")
        sarif_file.unlink(missing_ok=True)
        return SarifLog(runs=[new_run("trivy")])
    except subprocess.TimeoutExpired:
        logger.warning("trivy timed out after 300s — skipping")
        sarif_file.unlink(missing_ok=True)
        return SarifLog(runs=[new_run("trivy")])
    if not sarif_file.exists() or sarif_file.stat().st_size == 0:
        logger.debug("trivy produced no SARIF output")
        sarif_file.unlink(missing_ok=True)
        return SarifLog(runs=[new_run("trivy")])

    try:
        sarif_result = read_sarif(sarif_file)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse trivy SARIF output: {}", exc)
        return SarifLog(runs=[new_run("trivy")])
    else:
        total = sum(len(r.results) for r in sarif_result.runs)
        logger.debug("trivy found {} issues", total)
        return sarif_result
    finally:
        sarif_file.unlink(missing_ok=True)
