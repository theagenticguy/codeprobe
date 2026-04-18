"""Bootstrap stage: run GitNexus analysis for code intelligence graph.

Prefers the ``gitnexus-sidecar:1.6.2`` Docker image for reproducible
analysis when Docker is available and the image is built locally; otherwise
falls back to ``npx gitnexus analyze``.  The analysis builds the structural
code graph used by Claude Code for impact analysis, debugging, and
refactoring.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from pathlib import Path

from codeprobe.bootstrap import BootstrapStage, StageResult

_GITNEXUS_TIMEOUT = 180  # seconds
_SIDECAR_IMAGE = "gitnexus-sidecar:1.6.2"
_SIDECAR_DOCKERFILE_HINT = "src/codeprobe/ci/templates/gitnexus-sidecar.Dockerfile"


def run_gitnexus_stage(repo_path: Path) -> StageResult:
    """Run GitNexus analysis on the target repository.

    Prefers the pinned Docker sidecar image when available; otherwise falls
    back to ``npx gitnexus analyze``.  GitNexus v1.6.2+ automatically
    compares ``git rev-parse HEAD`` against ``.gitnexus/meta.json`` and
    reuses prior output when HEAD is unchanged — no explicit staleness flag
    needed.

    Args:
        repo_path: Path to the repository root.

    Returns:
        StageResult indicating what happened.
    """
    if _docker_available() and _sidecar_image_available():
        command = _docker_command(repo_path)
        runner = "docker sidecar"
    elif _has_npx_or_gitnexus():
        command = ["npx", "gitnexus", "analyze", "--skip-agents-md"]
        runner = "npx"
        if _docker_available():
            logger.info(
                "Docker is available but '{}' is not built. "
                "Build it from {} for reproducible analysis. Falling back to npx.",
                _SIDECAR_IMAGE,
                _SIDECAR_DOCKERFILE_HINT,
            )
    else:
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="skipped",
            message=(
                "Neither Docker + 'gitnexus-sidecar:1.6.2' nor 'npx'/'gitnexus' "
                "found on PATH. Install Node.js and run: npm install -g gitnexus@1.6.2 "
                f"(or build the sidecar: docker build -t {_SIDECAR_IMAGE} "
                f"-f {_SIDECAR_DOCKERFILE_HINT} .)"
            ),
        )

    logger.info("Running GitNexus analysis in {} via {}", repo_path, runner)

    try:
        result = subprocess.run(
            command,
            cwd=repo_path,
            timeout=_GITNEXUS_TIMEOUT,
            capture_output=True,
            text=True,
            check=False,
        )
    except subprocess.TimeoutExpired:
        logger.warning("GitNexus analysis timed out after {}s", _GITNEXUS_TIMEOUT)
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="failed",
            message=f"GitNexus timed out after {_GITNEXUS_TIMEOUT}s — run 'npx gitnexus analyze' manually",
        )
    except FileNotFoundError:
        logger.warning("{} not found when attempting to run GitNexus", runner)
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="skipped",
            message=(f"'{runner}' disappeared from PATH during execution. Ensure Node.js (or Docker) is installed."),
        )

    if result.returncode != 0:
        stderr_summary = (result.stderr or "").strip()[:200]
        logger.warning("GitNexus analysis failed (exit {}): {}", result.returncode, stderr_summary)
        return StageResult(
            stage=BootstrapStage.GITNEXUS,
            status="failed",
            message=f"GitNexus exited with code {result.returncode}: {stderr_summary}",
        )

    gitnexus_dir = repo_path / ".gitnexus"
    created_files = [str(gitnexus_dir)] if gitnexus_dir.is_dir() else []

    logger.info("GitNexus analysis complete (via {})", runner)
    return StageResult(
        stage=BootstrapStage.GITNEXUS,
        status="created",
        files=created_files,
        message=f"GitNexus code intelligence graph generated (runner: {runner})",
    )


def _has_npx_or_gitnexus() -> bool:
    """Return True if either ``gitnexus`` or ``npx`` is on the system PATH."""
    if shutil.which("gitnexus"):
        return True
    return bool(shutil.which("npx"))


def _docker_available() -> bool:
    """Return True if Docker is installed and the daemon is responsive.

    Uses a short ``docker info`` probe (5s timeout) so a hung daemon or a
    CLI without a running daemon does not block bootstrap.
    """
    if not shutil.which("docker"):
        return False
    try:
        subprocess.run(
            ["docker", "info"],
            capture_output=True,
            timeout=5,
            check=True,
        )
    except (subprocess.SubprocessError, OSError):
        return False
    return True


def _sidecar_image_available() -> bool:
    """Return True if the pinned ``gitnexus-sidecar:1.6.2`` image is built locally.

    We never pull or build automatically — consumers opt in by building the
    Dockerfile template shipped in ``src/codeprobe/ci/templates/``.
    """
    try:
        subprocess.run(
            ["docker", "image", "inspect", _SIDECAR_IMAGE],
            capture_output=True,
            timeout=5,
            check=True,
        )
    except (subprocess.SubprocessError, OSError):
        return False
    return True


def _docker_command(repo_path: Path) -> list[str]:
    """Build the ``docker run`` invocation for the sidecar image."""
    return [
        "docker",
        "run",
        "--rm",
        "-v",
        f"{repo_path}:/workspace",
        "-w",
        "/workspace",
        _SIDECAR_IMAGE,
        "analyze",
        "--skip-agents-md",
    ]
