"""Biome TypeScript/JSX lint and format scanner with SARIF wrapper.

Runs ``npx @biomejs/biome check --reporter=json`` and converts the JSON
diagnostics output into SARIF results. Biome does not support SARIF natively,
so the JSON diagnostics are parsed and converted.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from loguru import logger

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
    "fatal": "error",
    "error": "error",
    "warning": "warning",
    "information": "note",
    "hint": "note",
}


def _parse_biome_diagnostics(data: dict | list, repo_path: Path) -> list[Result]:
    """Parse biome JSON diagnostics into SARIF Results.

    Biome JSON output can be a dict with a ``diagnostics`` key or a
    list of diagnostics directly, depending on the version.

    Args:
        data: Parsed JSON output from biome.
        repo_path: Repository root for relativizing paths.

    Returns:
        List of SARIF Result objects.
    """
    results: list[Result] = []

    diagnostics: list[dict] = []
    if isinstance(data, dict):
        diagnostics = data.get("diagnostics", [])
    elif isinstance(data, list):
        diagnostics = data

    for diag in diagnostics:
        severity = diag.get("severity", "warning")
        level = _SEVERITY_MAP.get(severity, "warning")
        message_text = diag.get("message", "")
        # biome may nest message in a list of text fragments
        if isinstance(message_text, list):
            message_text = "".join(
                part.get("content", str(part)) if isinstance(part, dict) else str(part) for part in message_text
            )

        category = diag.get("category", "biome/check")

        # Extract location from the diagnostic.
        location = diag.get("location", {})
        filepath = location.get("path", {})
        if isinstance(filepath, dict):
            filepath = filepath.get("file", "")

        locations: list[Location] = []
        if filepath:
            try:
                rel_path = Path(filepath).resolve().relative_to(repo_path.resolve())
            except ValueError:
                rel_path = Path(filepath)

            span = location.get("span", None)
            source_code = location.get("sourceCode", "")

            region: Region | None = None
            if span and source_code:
                # span is [start_offset, end_offset] — convert to line/col using source.
                start_offset = span[0] if isinstance(span, list) else span.get("start", 0)
                line = source_code[:start_offset].count("\n") + 1
                last_newline = source_code.rfind("\n", 0, start_offset)
                col = start_offset - last_newline
                region = Region(start_line=line, start_column=col)
            elif span:
                # No source code, just mark line 1.
                region = Region(start_line=1)

            locations.append(
                Location(
                    physical_location=PhysicalLocation(
                        artifact_location=ArtifactLocation(uri=str(rel_path)),
                        region=region,
                    ),
                ),
            )

        results.append(
            Result(
                rule_id=category,
                level=level,
                message=Message(text=message_text),
                locations=locations,
            ),
        )

    return results


def run(repo_path: Path, src_dir: str = "src/") -> SarifLog:
    """Run biome check and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (relative to *repo_path*).

    Returns:
        SarifLog with lint/format findings, or an empty log on failure.
    """
    target = repo_path / src_dir
    cmd = ["npx", "@biomejs/biome", "check", "--reporter=json", str(target)]
    logger.debug("Running biome: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("npx/biome not found — skipping")
        return SarifLog(runs=[new_run("biome")])
    except subprocess.TimeoutExpired:
        logger.warning("biome timed out after 300s — skipping")
        return SarifLog(runs=[new_run("biome")])

    # biome exits non-zero when it finds issues -- that's expected.
    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("biome produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("biome")])

    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse biome JSON output: {}", exc)
        return SarifLog(runs=[new_run("biome")])

    sarif_run = new_run("biome", info_uri="https://biomejs.dev")
    sarif_run.results = _parse_biome_diagnostics(data, repo_path)

    logger.debug("biome found {} issues", len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
