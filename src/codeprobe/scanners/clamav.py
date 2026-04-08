"""ClamAV malware/virus scanner with SARIF wrapper.

Runs ``clamscan -r --infected --no-summary`` against the repository and
parses the text output into SARIF results. Lines matching ``FOUND`` indicate
detected malware signatures.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from loguru import logger

from codeprobe.sarif import (
    ArtifactLocation,
    Location,
    Message,
    PhysicalLocation,
    Result,
    SarifLog,
    new_run,
)

# ClamAV output line format: /path/to/file: VirusName FOUND
_LINE_RE = re.compile(r"^(.+?):\s+(.+?)\s+FOUND$")


def run(repo_path: Path) -> SarifLog:
    """Run clamscan and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with malware detection findings, or an empty log on failure.
    """
    cmd = [
        "clamscan",
        "-r",
        "--infected",
        "--no-summary",
        str(repo_path),
    ]
    logger.debug("Running clamscan: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("clamscan not found — skipping")
        return SarifLog(runs=[new_run("clamav")])
    except subprocess.TimeoutExpired:
        logger.warning("clamscan timed out after 300s — skipping")
        return SarifLog(runs=[new_run("clamav")])

    sarif_run = new_run("clamav", info_uri="https://www.clamav.net")

    # clamscan exits with 1 when infections are found -- that's expected.
    output = result.stdout or ""
    for line in output.splitlines():
        m = _LINE_RE.match(line.strip())
        if not m:
            continue
        filepath, virus_name = m.groups()

        # Make paths relative to repo root for cleaner SARIF URIs.
        try:
            rel_path = Path(filepath).resolve().relative_to(repo_path.resolve())
        except ValueError:
            rel_path = Path(filepath)

        sarif_run.results.append(
            Result(
                rule_id="malware-detected",
                level="error",
                message=Message(text=f"Malware signature detected: {virus_name}"),
                locations=[
                    Location(
                        physical_location=PhysicalLocation(
                            artifact_location=ArtifactLocation(uri=str(rel_path)),
                        ),
                    ),
                ],
            ),
        )

    logger.debug("clamscan found {} infections", len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
