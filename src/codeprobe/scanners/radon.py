"""Radon cyclomatic-complexity scanner with SARIF wrapper.

Runs ``uvx radon cc --json`` and converts high-complexity functions (rank C
or worse, i.e. complexity > 10) into SARIF warning results.

Radon JSON structure::

    {
        "file.py": [
            {"name": "func", "lineno": 10, "complexity": 15, "rank": "C", "type": "function", ...},
            ...
        ]
    }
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

# Complexity ranks that warrant a warning: C (11-15), D (16-20), E (21-25), F (26+).
_HIGH_COMPLEXITY_RANKS = {"C", "D", "E", "F"}


def run(repo_path: Path, src_dir: str = "src/") -> SarifLog:
    """Run radon cc and return SARIF results for high-complexity functions.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (relative to *repo_path*).

    Returns:
        SarifLog with complexity warnings, or an empty log on failure.
    """
    target = repo_path / src_dir
    cmd = ["uvx", "radon", "cc", str(target), "--json"]
    logger.debug("Running radon: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("radon not found — skipping")
        return SarifLog(runs=[new_run("radon")])
    except subprocess.TimeoutExpired:
        logger.warning("radon timed out after 300s — skipping")
        return SarifLog(runs=[new_run("radon")])

    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("radon produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("radon")])

    try:
        data: dict[str, list[dict]] = json.loads(stdout)
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse radon JSON output: {}", exc)
        return SarifLog(runs=[new_run("radon")])

    sarif_run = new_run("radon", info_uri="https://github.com/rubik/radon")

    for filepath, blocks in data.items():
        # Make paths relative to repo root for cleaner SARIF URIs.
        try:
            rel_path = Path(filepath).resolve().relative_to(repo_path.resolve())
        except ValueError:
            rel_path = Path(filepath)

        for block in blocks:
            rank = block.get("rank", "A")
            if rank not in _HIGH_COMPLEXITY_RANKS:
                continue

            name = block.get("name", "<unknown>")
            complexity = block.get("complexity", 0)
            lineno = block.get("lineno", 1)
            block_type = block.get("type", "function")

            sarif_run.results.append(
                Result(
                    rule_id=f"high-complexity-{rank.lower()}",
                    level="warning",
                    message=Message(
                        text=f"{block_type} '{name}' has cyclomatic complexity {complexity} (rank {rank})",
                    ),
                    locations=[
                        Location(
                            physical_location=PhysicalLocation(
                                artifact_location=ArtifactLocation(uri=str(rel_path)),
                                region=Region(start_line=lineno),
                            ),
                        ),
                    ],
                ),
            )

    logger.debug("radon found {} high-complexity blocks", len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
