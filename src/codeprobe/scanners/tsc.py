"""TypeScript type checker (tsc) scanner with SARIF wrapper.

Runs ``npx tsc --noEmit --pretty false`` and parses the text output into
SARIF results. tsc outputs lines in the format::

    file.ts(line,col): error TS2322: message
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
    Region,
    Result,
    SarifLog,
    new_run,
)

_LINE_RE = re.compile(
    r"^(.+?)\((\d+),(\d+)\):\s+(error|warning)\s+(TS\d+):\s+(.+)$",
)

_LEVEL_MAP = {
    "error": "error",
    "warning": "warning",
}


def run(repo_path: Path) -> SarifLog:
    """Run tsc and return SARIF results.

    Args:
        repo_path: Root of the repository to scan (must contain ``tsconfig.json``).

    Returns:
        SarifLog with type-checking findings, or an empty log on failure.
    """
    tsconfig = repo_path / "tsconfig.json"
    if not tsconfig.exists():
        logger.debug("No tsconfig.json found at {} — skipping tsc", repo_path)
        return SarifLog(runs=[new_run("tsc")])

    cmd = ["npx", "tsc", "--noEmit", "--pretty", "false"]
    logger.debug("Running tsc: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("npx/tsc not found — skipping")
        return SarifLog(runs=[new_run("tsc")])
    except subprocess.TimeoutExpired:
        logger.warning("tsc timed out after 300s — skipping")
        return SarifLog(runs=[new_run("tsc")])

    sarif_run = new_run("tsc", info_uri="https://www.typescriptlang.org")

    # tsc writes diagnostics to stdout.
    output = result.stdout or ""
    for line in output.splitlines():
        m = _LINE_RE.match(line.strip())
        if not m:
            continue
        filepath, lineno, col, level_str, rule_id, message = m.groups()
        level = _LEVEL_MAP.get(level_str, "warning")

        # Make paths relative to repo root for cleaner SARIF URIs.
        try:
            rel_path = Path(filepath).resolve().relative_to(repo_path.resolve())
        except ValueError:
            rel_path = Path(filepath)

        sarif_run.results.append(
            Result(
                rule_id=rule_id,
                level=level,
                message=Message(text=message),
                locations=[
                    Location(
                        physical_location=PhysicalLocation(
                            artifact_location=ArtifactLocation(uri=str(rel_path)),
                            region=Region(start_line=int(lineno), start_column=int(col)),
                        ),
                    ),
                ],
            ),
        )

    logger.debug("tsc found {} issues", len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
