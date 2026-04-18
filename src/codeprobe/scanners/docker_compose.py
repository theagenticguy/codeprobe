"""Docker Compose IaC scanner wrapping Checkov (yaml + secrets frameworks).

Discovers ``docker-compose.yml`` / ``compose.yml`` (and variants) in the
repository, then runs Checkov with the ``yaml`` and ``secrets`` frameworks
against each compose file. Checkov does not expose a ``docker_compose``
framework directly; compose files are treated as YAML and additionally
swept for hardcoded secrets (hardcoded DB passwords, high-entropy tokens,
etc.). Results from all compose files are merged into one SARIF log.

The run is renamed to ``checkov-docker-compose`` so it stays distinguishable
from the broader :mod:`codeprobe.scanners.checkov` scanner in merged SARIF
output.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from loguru import logger

from codeprobe.sarif import SarifLog, merge_sarif, new_run, read_sarif

_SKIP_DIRS: frozenset[str] = frozenset(
    {"node_modules", ".venv", "venv", "dist", "build", "target", ".git", ".codeprobe"},
)

_COMPOSE_FILENAMES: tuple[str, ...] = (
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
)

# Checkov frameworks used for docker-compose scanning. Checkov has no
# dedicated ``docker_compose`` framework; compose files are covered by
# ``yaml`` (generic YAML policies) and ``secrets`` (hardcoded credentials).
_CHECKOV_FRAMEWORKS: str = "yaml,secrets"

_TOOL_NAME: str = "checkov-docker-compose"


def _find_compose_files(repo_path: Path) -> list[Path]:
    """Discover docker-compose / compose files in the repo.

    Matches the canonical filenames plus ``docker-compose.*.yml`` overrides
    at the repo root. Skips common vendored and build-output directories.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        Sorted list of unique compose file paths.
    """
    found: set[Path] = set()

    for name in _COMPOSE_FILENAMES:
        for p in repo_path.rglob(name):
            if not p.is_file():
                continue
            if any(part in _SKIP_DIRS for part in p.parts):
                continue
            found.add(p.resolve())

    # docker-compose.override.yml, docker-compose.prod.yml, etc. (root-level).
    for pattern in ("docker-compose.*.yml", "docker-compose.*.yaml"):
        for p in repo_path.glob(pattern):
            if p.is_file():
                found.add(p.resolve())

    return sorted(found)


def _scan_one(compose_file: Path, repo_path: Path) -> SarifLog:
    """Run Checkov on a single compose file and return a SarifLog.

    Args:
        compose_file: Path to the compose file to scan.
        repo_path: Repository root (used as cwd and for relative URIs).

    Returns:
        SarifLog with findings, or an empty log on failure.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        cmd = [
            "checkov",
            "-f",
            str(compose_file),
            "--framework",
            _CHECKOV_FRAMEWORKS,
            "-o",
            "sarif",
            "--output-file-path",
            tmpdir,
            "--quiet",
            "--compact",
            "--soft-fail",
        ]
        logger.debug("Running checkov (docker_compose): {}", " ".join(cmd))

        try:
            subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=180,
                cwd=str(repo_path),
                check=False,
            )
        except FileNotFoundError:
            logger.warning("checkov not found — skipping docker_compose scanner")
            return SarifLog(runs=[new_run(_TOOL_NAME)])
        except subprocess.TimeoutExpired:
            logger.warning("docker_compose: checkov timed out after 180s — skipping")
            return SarifLog(runs=[new_run(_TOOL_NAME)])

        sarif_file = Path(tmpdir) / "results_sarif.sarif"
        if not sarif_file.exists():
            logger.debug("docker_compose: checkov produced no SARIF file for {}", compose_file)
            return SarifLog(runs=[new_run(_TOOL_NAME)])

        try:
            return read_sarif(sarif_file)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Failed to parse checkov SARIF output for {}: {}", compose_file, exc)
            return SarifLog(runs=[new_run(_TOOL_NAME)])


def run(repo_path: Path) -> SarifLog:
    """Run Checkov against all discovered docker-compose files.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with docker-compose findings merged across all files. Returns
        an empty log when no compose files are present or the tool is missing.
    """
    files = _find_compose_files(repo_path)
    if not files:
        logger.debug("docker_compose: no compose files found in {}", repo_path)
        return SarifLog(runs=[new_run(_TOOL_NAME)])

    logger.debug("docker_compose: scanning {} compose file(s)", len(files))

    logs = [_scan_one(f, repo_path) for f in files]
    merged = merge_sarif(*logs) if logs else SarifLog(runs=[new_run(_TOOL_NAME)])

    # Rename any "Checkov" runs so they stay distinguishable from the broader
    # checkov scanner in a merged SARIF output.
    for run_obj in merged.runs:
        if run_obj.tool.driver.name.lower().startswith("checkov"):
            run_obj.tool.driver.name = _TOOL_NAME

    total = sum(len(r.results) for r in merged.runs)
    logger.debug("docker_compose: found {} issue(s) across {} compose file(s)", total, len(files))
    return merged
