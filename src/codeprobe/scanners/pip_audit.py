"""pip-audit Python dependency audit scanner with SARIF wrapper.

Runs ``uvx pip-audit --format json`` to check Python dependencies for known
vulnerabilities. The JSON output is parsed and converted into SARIF results.
"""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path

from codeprobe.sarif import (
    ArtifactLocation,
    Location,
    Message,
    PhysicalLocation,
    Region,
    Result,
    SarifLog,
    new_run,
)


def _find_requirements_source(repo_path: Path) -> list[str]:
    """Determine the best source for pip-audit to scan.

    Args:
        repo_path: Root of the repository.

    Returns:
        Additional CLI arguments for pip-audit, or an empty list to
        let pip-audit auto-detect.
    """
    if (repo_path / "pyproject.toml").exists():
        return ["-r", str(repo_path / "pyproject.toml")] if not (repo_path / "requirements.txt").exists() else []
    if (repo_path / "requirements.txt").exists():
        return ["-r", str(repo_path / "requirements.txt")]
    return []


def _parse_vulnerabilities(data: list[dict], repo_path: Path) -> list[Result]:
    """Parse pip-audit JSON output into SARIF Results.

    pip-audit JSON output is an array of objects with::

        {
            "name": "package-name",
            "version": "1.0.0",
            "vulns": [{"id": "PYSEC-2023-1234", "fix_versions": ["1.0.1"], "description": "..."}],
        }

    Args:
        data: Parsed JSON output from pip-audit.
        repo_path: Repository root for location context.

    Returns:
        List of SARIF Result objects.
    """
    results: list[Result] = []

    for dep in data:
        name = dep.get("name", "unknown")
        version = dep.get("version", "unknown")
        vulns = dep.get("vulns", [])

        for vuln in vulns:
            vuln_id = vuln.get("id", "UNKNOWN")
            fix_versions = vuln.get("fix_versions", [])
            description = vuln.get("description", "")

            fix_info = f" (fix available: {', '.join(fix_versions)})" if fix_versions else ""
            message_text = f"{name}=={version} has vulnerability {vuln_id}{fix_info}"
            if description:
                message_text += f": {description[:200]}"

            # Point to pyproject.toml or requirements.txt as the location.
            location_file = "pyproject.toml"
            if (repo_path / "requirements.txt").exists():
                location_file = "requirements.txt"

            results.append(
                Result(
                    rule_id=vuln_id,
                    level="error",
                    message=Message(text=message_text),
                    locations=[
                        Location(
                            physical_location=PhysicalLocation(
                                artifact_location=ArtifactLocation(uri=location_file),
                                region=Region(start_line=1),
                            ),
                        ),
                    ],
                ),
            )

    return results


def run(repo_path: Path) -> SarifLog:
    """Run pip-audit and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with dependency vulnerability findings, or an empty log
        on failure.
    """
    extra_args = _find_requirements_source(repo_path)
    cmd = ["uvx", "pip-audit", "--format", "json", "--desc", *extra_args]
    logger.debug("Running pip-audit: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("pip-audit not found — skipping")
        return SarifLog(runs=[new_run("pip-audit")])
    except subprocess.TimeoutExpired:
        logger.warning("pip-audit timed out after 300s — skipping")
        return SarifLog(runs=[new_run("pip-audit")])

    # pip-audit exits non-zero when vulnerabilities are found -- that's expected.
    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("pip-audit produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("pip-audit")])

    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse pip-audit JSON output: {}", exc)
        return SarifLog(runs=[new_run("pip-audit")])

    # pip-audit JSON can be a dict with "dependencies" key or a list directly.
    deps: list[dict] = []
    if isinstance(data, dict):
        deps = data.get("dependencies", [])
    elif isinstance(data, list):
        deps = data

    sarif_run = new_run("pip-audit", info_uri="https://github.com/pypa/pip-audit")
    sarif_run.results = _parse_vulnerabilities(deps, repo_path)

    logger.debug("pip-audit found {} vulnerabilities", len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
