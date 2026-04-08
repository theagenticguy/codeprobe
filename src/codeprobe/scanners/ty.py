"""ty type-checker scanner with SARIF wrapper.

Runs ``uvx ty check`` and parses the text output from stderr into SARIF
results. ty outputs lines in the format::

    error[rule-name] file.py:line:col: message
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
    r"^(error|warning|info)\[([^\]]+)\]\s+(.+?):(\d+):(\d+):\s+(.+)$",
)

_LEVEL_MAP = {
    "error": "error",
    "warning": "warning",
    "info": "note",
}


def run(repo_path: Path, src_dir: str = "src/") -> SarifLog:
    """Run ty check and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (relative to *repo_path*).

    Returns:
        SarifLog with type-checking findings, or an empty log on failure.
    """
    target = repo_path / src_dir
    cmd = ["uvx", "ty", "check", str(target)]
    logger.debug("Running ty: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("ty not found — skipping")
        return SarifLog(runs=[new_run("ty")])
    except subprocess.TimeoutExpired:
        logger.warning("ty timed out after 300s — skipping")
        return SarifLog(runs=[new_run("ty")])

    sarif_run = new_run("ty", info_uri="https://github.com/astral-sh/ty")

    # ty writes diagnostics to stderr.
    output = result.stderr or result.stdout or ""
    for line in output.splitlines():
        m = _LINE_RE.match(line.strip())
        if not m:
            continue
        level_str, rule_name, filepath, lineno, col, message = m.groups()
        level = _LEVEL_MAP.get(level_str, "warning")

        # Make paths relative to repo root for cleaner SARIF URIs.
        try:
            rel_path = Path(filepath).resolve().relative_to(repo_path.resolve())
        except ValueError:
            rel_path = Path(filepath)

        sarif_run.results.append(
            Result(
                rule_id=rule_name,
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

    logger.debug("ty found {} issues", len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
