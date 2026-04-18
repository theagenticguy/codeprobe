"""Spectral OpenAPI/Swagger linter with native SARIF output.

Discovers OpenAPI 3.x and Swagger 2.0 specs at the repo root and in
``docs/`` and ``api/`` subdirectories (YAML/JSON with a top-level
``openapi:`` or ``swagger:`` key) and runs ``spectral lint --format sarif``
on them. Spectral supports SARIF natively via the ``--format sarif`` flag.

If the repo has no user-supplied spectral ruleset (``.spectral.yaml``,
``.spectral.yml``, ``.spectral.json``, or ``.spectral.js`` at root), a
default ``spectral:oas`` ruleset is written to a temp file and passed via
``--ruleset``; otherwise spectral auto-discovers the user's ruleset.
"""

from __future__ import annotations

import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from loguru import logger

from codeprobe.sarif import SarifLog, new_run
from codeprobe.tools.openapi_discovery import find_openapi_files, openapi_kind

if TYPE_CHECKING:
    from collections.abc import Iterator


_RULESET_FILENAMES = (
    ".spectral.yaml",
    ".spectral.yml",
    ".spectral.json",
    ".spectral.js",
)

_DEFAULT_RULESET = 'extends: ["spectral:oas"]\n'


def _find_openapi_files(repo_path: Path) -> list[Path]:
    """Discover OpenAPI/Swagger files at the repo root, ``docs/``, and ``api/``.

    Thin wrapper around ``tools.openapi_discovery.find_openapi_files`` for
    backwards-compatibility with existing tests.
    """
    return find_openapi_files(repo_path)


def _looks_like_openapi(path: Path) -> bool:
    """Return True if *path* appears to be an OpenAPI v3 or Swagger v2 spec."""
    return openapi_kind(path) is not None


def _repo_has_ruleset(repo_path: Path) -> bool:
    """Return True if the repo ships a spectral ruleset at its root."""
    return any((repo_path / name).exists() for name in _RULESET_FILENAMES)


@contextmanager
def _ruleset_for(repo_path: Path) -> Iterator[Path | None]:
    """Yield a ruleset path for spectral, or ``None`` to auto-discover.

    If the repo already has a spectral config, yields ``None`` so spectral's
    own discovery is used. Otherwise writes a default ``spectral:oas``
    ruleset to a temp file and yields its path; the file is cleaned up on
    exit.

    Args:
        repo_path: Root of the repository.

    Yields:
        Path to a ruleset, or ``None``.
    """
    if _repo_has_ruleset(repo_path):
        yield None
        return

    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".yaml",
        prefix="codeprobe-spectral-",
        delete=False,
        encoding="utf-8",
    ) as fh:
        fh.write(_DEFAULT_RULESET)
        ruleset_path = Path(fh.name)
    try:
        yield ruleset_path
    finally:
        ruleset_path.unlink(missing_ok=True)


def run(repo_path: Path) -> SarifLog:
    """Run spectral on discovered OpenAPI specs and return merged SARIF results.

    Graceful-degrades: if no specs are found, spectral is not installed, or
    parsing fails, returns an empty :class:`~codeprobe.sarif.SarifLog` with
    a ``spectral`` driver so the scan still produces a well-formed log.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        SarifLog with spectral findings, or an empty log on failure.
    """
    files = _find_openapi_files(repo_path)
    if not files:
        logger.debug("spectral: no OpenAPI/Swagger files found in {}", repo_path)
        return SarifLog(runs=[new_run("spectral")])

    logger.debug("spectral: linting {} file(s)", len(files))

    with _ruleset_for(repo_path) as ruleset:
        cmd = ["spectral", "lint", "--format", "sarif", "--fail-severity", "hint"]
        if ruleset is not None:
            cmd.extend(["--ruleset", str(ruleset)])
        cmd.extend(str(p) for p in files)
        logger.debug("Running spectral: {}", " ".join(cmd))

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                cwd=str(repo_path),
                check=False,
            )
        except FileNotFoundError:
            logger.warning("spectral not found — skipping")
            return SarifLog(runs=[new_run("spectral")])
        except subprocess.TimeoutExpired:
            logger.warning("spectral timed out after 120s — skipping")
            return SarifLog(runs=[new_run("spectral")])

    stdout = result.stdout.strip()
    if not stdout:
        logger.debug("spectral produced no output (exit {})", result.returncode)
        return SarifLog(runs=[new_run("spectral")])

    try:
        return SarifLog.model_validate_json(stdout)
    except (ValueError, TypeError) as exc:
        logger.warning("Failed to parse spectral SARIF output: {}", exc)
        return SarifLog(runs=[new_run("spectral")])
