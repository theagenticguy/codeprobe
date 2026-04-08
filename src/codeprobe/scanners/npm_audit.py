"""npm/pnpm audit dependency scanner with SARIF wrapper.

Runs ``npm audit --json`` or ``pnpm audit --json`` (auto-detected by the
presence of ``pnpm-lock.yaml``) and converts the JSON advisory output into
SARIF results.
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

_SEVERITY_MAP = {
    "critical": "error",
    "high": "error",
    "moderate": "warning",
    "low": "note",
    "info": "note",
}


def _detect_package_manager(repo_path: Path) -> str:
    """Detect whether to use npm or pnpm.

    Args:
        repo_path: Root of the repository.

    Returns:
        ``"pnpm"`` if ``pnpm-lock.yaml`` exists, otherwise ``"npm"``.
    """
    if (repo_path / "pnpm-lock.yaml").exists():
        return "pnpm"
    return "npm"


def _parse_npm_audit(data: dict, _repo_path: Path) -> list[Result]:
    """Parse npm audit JSON output into SARIF Results.

    npm audit JSON v2 format has a ``vulnerabilities`` dict keyed by
    package name, each containing ``severity``, ``via`` (list), ``range``,
    and ``fixAvailable``.

    Args:
        data: Parsed JSON output from npm audit.
        _repo_path: Repository root for location context (unused, kept for API consistency).

    Returns:
        List of SARIF Result objects.
    """
    results: list[Result] = []

    # npm audit v2 format
    vulns = data.get("vulnerabilities", {})
    for pkg_name, vuln_info in vulns.items():
        severity = vuln_info.get("severity", "moderate")
        level = _SEVERITY_MAP.get(severity, "warning")
        fix_available = vuln_info.get("fixAvailable", False)

        # Extract advisory details from "via" field.
        via_items = vuln_info.get("via", [])
        advisories: list[str] = []
        for via in via_items:
            if isinstance(via, dict):
                title = via.get("title", "")
                url = via.get("url", "")
                advisory_text = title or url
                if advisory_text:
                    advisories.append(advisory_text)
            elif isinstance(via, str):
                advisories.append(via)

        range_str = vuln_info.get("range", "")
        fix_info = " (fix available)" if fix_available else ""
        advisory_detail = f" — {'; '.join(advisories)}" if advisories else ""

        message_text = f"{pkg_name} {range_str}: {severity} severity vulnerability{fix_info}{advisory_detail}"

        # Point to package.json as the location.
        location_file = "package.json"

        results.append(
            Result(
                rule_id=f"npm-audit/{severity}",
                level=level,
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


def _parse_pnpm_audit(data: dict, _repo_path: Path) -> list[Result]:
    """Parse pnpm audit JSON output into SARIF Results.

    pnpm audit JSON format has an ``advisories`` dict keyed by advisory ID.

    Args:
        data: Parsed JSON output from pnpm audit.
        _repo_path: Repository root for location context (unused, kept for API consistency).

    Returns:
        List of SARIF Result objects.
    """
    results: list[Result] = []

    advisories = data.get("advisories", {})
    for advisory_id, advisory in advisories.items():
        severity = advisory.get("severity", "moderate")
        level = _SEVERITY_MAP.get(severity, "warning")
        title = advisory.get("title", "Unknown vulnerability")
        module_name = advisory.get("module_name", "unknown")
        vulnerable_versions = advisory.get("vulnerable_versions", "")
        patched_versions = advisory.get("patched_versions", "")
        url = advisory.get("url", "")

        fix_info = f" (patched in {patched_versions})" if patched_versions else ""
        message_text = f"{module_name} {vulnerable_versions}: {title}{fix_info}"
        if url:
            message_text += f" — {url}"

        results.append(
            Result(
                rule_id=f"pnpm-audit/{advisory_id}",
                level=level,
                message=Message(text=message_text),
                locations=[
                    Location(
                        physical_location=PhysicalLocation(
                            artifact_location=ArtifactLocation(uri="package.json"),
                            region=Region(start_line=1),
                        ),
                    ),
                ],
            ),
        )

    return results


def run(repo_path: Path) -> SarifLog:
    """Run npm/pnpm audit and return SARIF results.

    Args:
        repo_path: Root of the repository to scan (must contain ``package.json``).

    Returns:
        SarifLog with dependency vulnerability findings, or an empty log
        on failure.
    """
    package_json = repo_path / "package.json"
    if not package_json.exists():
        logger.debug("No package.json found at {} — skipping npm audit", repo_path)
        return SarifLog(runs=[new_run("npm-audit")])

    pkg_manager = _detect_package_manager(repo_path)
    cmd = [pkg_manager, "audit", "--json"]
    logger.debug("Running {} audit: {}", pkg_manager, " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("{} not found — skipping", pkg_manager)
        return SarifLog(runs=[new_run("npm-audit")])
    except subprocess.TimeoutExpired:
        logger.warning("{} audit timed out after 300s — skipping", pkg_manager)
        return SarifLog(runs=[new_run("npm-audit")])

    # npm/pnpm audit exits non-zero when vulnerabilities are found -- that's expected.
    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("{} audit produced no output (exit {})", pkg_manager, result.returncode)
        return SarifLog(runs=[new_run("npm-audit")])

    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse {} audit JSON output: {}", pkg_manager, exc)
        return SarifLog(runs=[new_run("npm-audit")])

    sarif_run = new_run("npm-audit", info_uri="https://docs.npmjs.com/cli/commands/npm-audit")

    if pkg_manager == "pnpm":
        sarif_run.results = _parse_pnpm_audit(data, repo_path)
    else:
        sarif_run.results = _parse_npm_audit(data, repo_path)

    logger.debug("{} audit found {} vulnerabilities", pkg_manager, len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
