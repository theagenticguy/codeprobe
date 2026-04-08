"""Vulture dead-code scanner with SARIF wrapper.

Runs ``uvx vulture`` and parses the text output into SARIF results.
Vulture outputs lines in the format::

    src/file.py:42: unused function 'foo' (60% confidence)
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

_LINE_RE = re.compile(r"^(.+?):(\d+): (.+?) \((\d+)% confidence\)$")

_FINDING_TYPE_TO_RULE: list[tuple[str, str]] = [
    ("unused import", "unused-import"),
    ("unused function", "unused-function"),
    ("unused class", "unused-class"),
    ("unused method", "unused-method"),
    ("unused attribute", "unused-attribute"),
    ("unused variable", "unused-variable"),
    ("unused property", "unused-property"),
    ("unreachable code", "unreachable-code"),
]


def _extract_rule_id(description: str) -> str:
    """Derive a rule ID from the vulture finding description.

    Args:
        description: The finding text, e.g. "unused function 'foo'".

    Returns:
        A rule ID like ``unused-function``, ``unused-import``, etc.
    """
    lower = description.lower()
    for keyword, rule_id in _FINDING_TYPE_TO_RULE:
        if keyword in lower:
            return rule_id
    return "unused-code"


def run(repo_path: Path, src_dir: str = "src/") -> SarifLog:
    """Run vulture and return SARIF results.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (relative to *repo_path*).

    Returns:
        SarifLog with dead-code findings, or an empty log on failure.
    """
    target = repo_path / src_dir
    cmd = ["uvx", "vulture", str(target)]
    logger.debug("Running vulture: {}", " ".join(cmd))

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(repo_path),
        )
    except FileNotFoundError:
        logger.warning("vulture not found — skipping")
        return SarifLog(runs=[new_run("vulture")])
    except subprocess.TimeoutExpired:
        logger.warning("vulture timed out after 300s — skipping")
        return SarifLog(runs=[new_run("vulture")])

    sarif_run = new_run("vulture", info_uri="https://github.com/jendrikseipp/vulture")

    output = result.stdout or ""
    for line in output.splitlines():
        m = _LINE_RE.match(line.strip())
        if not m:
            continue
        filepath, lineno, description, confidence = m.groups()

        # Make paths relative to repo root for cleaner SARIF URIs.
        try:
            rel_path = Path(filepath).resolve().relative_to(repo_path.resolve())
        except ValueError:
            rel_path = Path(filepath)

        rule_id = _extract_rule_id(description)

        sarif_run.results.append(
            Result(
                rule_id=rule_id,
                level="warning",
                message=Message(text=f"{description} ({confidence}% confidence)"),
                locations=[
                    Location(
                        physical_location=PhysicalLocation(
                            artifact_location=ArtifactLocation(uri=str(rel_path)),
                            region=Region(start_line=int(lineno)),
                        ),
                    ),
                ],
            ),
        )

    logger.debug("vulture found {} issues", len(sarif_run.results))
    return SarifLog(runs=[sarif_run])
