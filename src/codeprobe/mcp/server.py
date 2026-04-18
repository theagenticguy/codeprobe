"""Stdio/HTTP MCP server exposing codeprobe's read-only tools.

Built on FastMCP 3.x. The server embeds the same deterministic pipeline
used by the CLI (scan, verdict, detect) and wraps the scanner catalog
and index artifacts behind a small surface of 7 read-only tools:

- ``scan`` — run static analysis scanners, return summary + SARIF
- ``verdict`` — compute change verdict between two refs
- ``detect`` — auto-detect languages, frameworks, IaC types
- ``check`` — verify external tool availability per scanner
- ``temporal_signals`` — read ``.codeprobe/git_temporal.json``
- ``list_scanners`` — return scanner catalog metadata
- ``index_status`` — freshness + heuristic_summary.json snapshot

All tools are read-only. No tool mutates the repo or writes outside
``.codeprobe/``. Every tool returns a JSON-serializable ``dict`` and
handles invalid paths gracefully with ``{"error": "..."}`` rather than
raising.

Example:
    >>> from codeprobe.mcp.server import mcp
    >>> mcp.run()  # stdio transport (default)
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

from codeprobe.config import DEFAULT_OUTPUT_DIR
from codeprobe.detect import detect_project
from codeprobe.scanners import run_all_scanners
from codeprobe.scanners.catalog import SCANNER_CATALOG
from codeprobe.verdict import compute_verdict

mcp: FastMCP = FastMCP("codeprobe")


@mcp.tool
def scan(
    path: str,
    scanners: list[str] | None = None,
    src_dir: str = "src/",
) -> dict[str, Any]:
    """Run codeprobe static analysis scanners.

    Returns a compact summary plus the full SARIF JSON so MCP clients
    can drill into individual findings without a second round trip.

    Args:
        path: Absolute path to the repository root.
        scanners: Optional explicit scanner names. ``None`` runs all
            applicable scanners driven by project detection.
        src_dir: Source directory relative to the repo root.

    Returns:
        Dict with ``total_findings``, ``error_count``, ``by_tool``, and
        the raw ``sarif`` payload. On invalid path returns ``{"error": ...}``.
    """
    repo = Path(path).resolve()
    if not repo.is_dir():
        return {"error": f"not a directory: {path}"}
    log = run_all_scanners(repo, src_dir=src_dir, scanners=scanners)
    total = sum(len(run.results) for run in log.runs)
    errors = sum(1 for run in log.runs for r in run.results if r.level == "error")
    return {
        "total_findings": total,
        "error_count": errors,
        "by_tool": {run.tool.driver.name: len(run.results) for run in log.runs},
        "sarif": json.loads(log.model_dump_json(by_alias=True, exclude_none=True)),
    }


@mcp.tool
def verdict(
    path: str,
    base: str = "main",
    head: str = "HEAD",
) -> dict[str, Any]:
    """Compute the change verdict between two git refs.

    Args:
        path: Absolute path to the repository root.
        base: Git base ref (default ``main``).
        head: Git head ref (default ``HEAD``).

    Returns:
        JSON-serializable ``VerdictResponse`` dict, or ``{"error": ...}``
        when the path is invalid.
    """
    repo = Path(path).resolve()
    if not repo.is_dir():
        return {"error": f"not a directory: {path}"}
    response = compute_verdict(repo, base_ref=base, head_ref=head)
    return json.loads(response.model_dump_json(by_alias=True, exclude_none=True))


@mcp.tool
def detect(path: str) -> dict[str, Any]:
    """Auto-detect project languages, frameworks, IaC types, and source dirs.

    Args:
        path: Absolute path to the repository root.

    Returns:
        JSON-serializable ``ProjectProfile`` dict, or ``{"error": ...}``
        when the path is invalid.
    """
    repo = Path(path).resolve()
    if not repo.is_dir():
        return {"error": f"not a directory: {path}"}
    profile = detect_project(repo)
    return json.loads(profile.model_dump_json(by_alias=True, exclude_none=True))


@mcp.tool
def check() -> dict[str, Any]:
    """Verify external tool availability for each scanner in the catalog.

    Returns:
        Dict with ``tools`` mapping each scanner name to ``installed``
        (bool), ``install_cmd``, and ``category``.
    """
    return {
        "tools": {
            name: {
                "installed": shutil.which(spec.install_cmd.split()[0]) is not None,
                "install_cmd": spec.install_cmd,
                "category": spec.category,
            }
            for name, spec in SCANNER_CATALOG.items()
        },
    }


@mcp.tool
def temporal_signals(path: str) -> dict[str, Any]:
    """Read ``.codeprobe/git_temporal.json`` and return its contents.

    Produced by ``codeprobe index`` — if absent, the caller is asked to
    run ``codeprobe index`` first.

    Args:
        path: Absolute path to the repository root.

    Returns:
        Parsed ``git_temporal.json`` payload, or ``{"error": ...}`` when
        the artifact is missing.
    """
    repo = Path(path).resolve()
    signals_path = repo / DEFAULT_OUTPUT_DIR / "git_temporal.json"
    if not signals_path.exists():
        return {"error": f"no temporal signals -- run `codeprobe index {path}` first"}
    try:
        return json.loads(signals_path.read_text())
    except (json.JSONDecodeError, OSError) as e:
        return {"error": f"failed to read git_temporal.json: {e}"}


@mcp.tool
def list_scanners() -> dict[str, Any]:
    """List all registered scanners with their metadata.

    Returns:
        Dict with ``scanners`` as a list of ``{name, category, languages,
        iac_types, sarif_native, install_cmd}`` entries, in catalog order.
    """
    return {
        "scanners": [
            {
                "name": name,
                "category": spec.category,
                "languages": sorted(spec.languages),
                "iac_types": sorted(spec.iac_types),
                "sarif_native": spec.sarif_native,
                "install_cmd": spec.install_cmd,
            }
            for name, spec in SCANNER_CATALOG.items()
        ],
    }


@mcp.tool
def index_status(path: str) -> dict[str, Any]:
    """Return freshness + counts for the codeprobe index at this repo.

    Args:
        path: Absolute path to the repository root.

    Returns:
        When ``heuristic_summary.json`` is present, ``{status: "present",
        age_seconds, summary}``. When missing, ``{status: "missing", hint}``.
    """
    repo = Path(path).resolve()
    out = repo / DEFAULT_OUTPUT_DIR
    summary = out / "heuristic_summary.json"
    if not summary.exists():
        return {"status": "missing", "hint": f"run `codeprobe index {path}` first"}
    try:
        data = json.loads(summary.read_text())
    except (json.JSONDecodeError, OSError) as e:
        return {"status": "error", "error": f"failed to read heuristic_summary.json: {e}"}
    mtime = summary.stat().st_mtime
    age_seconds = time.time() - mtime
    return {
        "status": "present",
        "age_seconds": int(age_seconds),
        "summary": data,
    }


__all__ = ["mcp"]
