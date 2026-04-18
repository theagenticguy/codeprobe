"""Post-merge SARIF enrichment with codeprobe-namespaced ``properties`` bags.

After the scanner runner merges per-scanner :class:`SarifLog` outputs, this
module attaches codeprobe-specific signals (blast_radius, churn_rank,
temporal fix density, test ratio, decayed churn, bus factor) to each
:class:`Result` via the SARIF v2.1.0 ``properties`` extension field (spec
§3.8). Run-level metadata (enrichment timestamp, schema version, sources)
is attached on :class:`Run`.

All keys are namespaced under ``codeprobe.*`` to avoid collision with other
SARIF extensions. Missing data sources are skipped silently -- no null
values are emitted. See ``docs/sarif-extensions.md`` for the full schema.

Example:
    >>> from pathlib import Path
    >>> from codeprobe.sarif import SarifLog
    >>> from codeprobe.scanners.enrichment import enrich_with_properties
    >>> enriched = enrich_with_properties(SarifLog(), Path("."))
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from loguru import logger

from codeprobe.config import DEFAULT_OUTPUT_DIR
from codeprobe.models.temporal_loader import (
    churn_rank_from_signals,
    load_temporal_signals,
)

if TYPE_CHECKING:
    from pathlib import Path

    from codeprobe.models.output import FileTemporalSignal
    from codeprobe.sarif import Result, SarifLog

_ENRICHMENT_VERSION = "1.0"
_NS = "codeprobe"


def enrich_with_properties(log: SarifLog, repo_path: Path) -> SarifLog:
    """Attach codeprobe-namespaced ``properties`` to every Result and Run.

    Reads ``.codeprobe/git_temporal.json`` and ``.codeprobe/git_hotspots.json``
    (plus optional ``.codeprobe/analysis_result.json`` for GitNexus blast
    radius) and decorates each :class:`Result` with per-file risk signals.
    The run itself receives enrichment metadata (timestamp, version,
    sources).

    Behavior:
        - Missing source files are skipped; their keys are omitted.
        - Results without a resolvable file path are left untouched.
        - If no source files are present, the log is returned unchanged.
        - The log is mutated in place but also returned for convenience.

    Args:
        log: The merged SARIF log produced by :func:`merge_sarif`.
        repo_path: Repository root (used to locate ``.codeprobe/``).

    Returns:
        The same :class:`SarifLog`, with ``properties`` bags populated.
    """
    out_dir = repo_path / DEFAULT_OUTPUT_DIR
    temporal_path = out_dir / "git_temporal.json"
    hotspots_path = out_dir / "git_hotspots.json"
    analysis_path = out_dir / "analysis_result.json"

    temporal = load_temporal_signals(temporal_path) if temporal_path.exists() else {}
    hotspots = _load_hotspots(hotspots_path)
    blast = _load_blast_radius(analysis_path)

    sources = [p.name for p in (temporal_path, hotspots_path, analysis_path) if p.exists()]
    if not sources:
        return log

    run_props = {
        f"{_NS}.enriched_at": datetime.now(tz=UTC).isoformat().replace("+00:00", "Z"),
        f"{_NS}.enrichment_version": _ENRICHMENT_VERSION,
        f"{_NS}.sources": sources,
    }

    for run in log.runs:
        run.properties = {**(run.properties or {}), **run_props}
        for result in run.results:
            file_path = _result_path(result)
            if not file_path:
                continue
            props = _build_properties(file_path, temporal, hotspots, blast)
            if props:
                result.properties = {**(result.properties or {}), **props}

    return log


def _result_path(result: Result) -> str | None:
    """Extract the first physical-location URI from a SARIF result.

    Args:
        result: SARIF result object.

    Returns:
        The ``artifact_location.uri`` of the first location, or ``None`` when
        the result has no locations or no physical-location artifact.
    """
    if not result.locations:
        return None
    loc = result.locations[0]
    artifact = loc.physical_location.artifact_location
    uri = artifact.uri
    if not uri:
        return None
    # Strip any query/fragment that some scanners emit on URIs.
    for sep in ("?", "#"):
        if sep in uri:
            uri = uri.split(sep, 1)[0]
    return uri or None


def _load_hotspots(path: Path) -> dict[str, int]:
    """Load ``git_hotspots.json`` into a ``{path: 1-indexed rank}`` map.

    Accepts the codeprobe shape ``{"hotspots": [{"path": ..., "commits": ...}]}``
    or a top-level list of entries. Rank 1 indicates the highest-churn file.

    Args:
        path: Filesystem path to ``git_hotspots.json``.

    Returns:
        Mapping from repo-relative path to 1-indexed rank; empty on failure.
    """
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError) as exc:
        logger.debug("Failed to parse hotspots artifact {}: {}", path, exc)
        return {}

    if isinstance(raw, dict):
        entries = raw.get("hotspots", [])
    elif isinstance(raw, list):
        entries = raw
    else:
        return {}

    ranks: dict[str, int] = {}
    for idx, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            continue
        entry_path = entry.get("path")
        if isinstance(entry_path, str) and entry_path:
            ranks.setdefault(entry_path, idx)
    return ranks


def _load_blast_radius(path: Path) -> dict[str, int]:
    """Load blast-radius data from ``analysis_result.json`` if available.

    Looks for ``risk_profile.areas[*].blast_radius`` keyed by ``area``.
    Since ``area`` is a functional grouping (not a file path), this is a
    best-effort signal: callers match result paths to area names when
    building per-result properties.

    Args:
        path: Filesystem path to ``analysis_result.json``.

    Returns:
        Mapping from area name to blast-radius count; empty on failure.
    """
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError) as exc:
        logger.debug("Failed to parse analysis artifact {}: {}", path, exc)
        return {}

    profile = raw.get("risk_profile") if isinstance(raw, dict) else None
    if not isinstance(profile, dict):
        return {}
    areas = profile.get("areas", [])
    if not isinstance(areas, list):
        return {}

    result: dict[str, int] = {}
    for area in areas:
        if not isinstance(area, dict):
            continue
        name = area.get("area")
        radius = area.get("blast_radius")
        if isinstance(name, str) and isinstance(radius, int):
            result[name] = radius
    return result


def _build_properties(
    file_path: str,
    temporal: dict[str, FileTemporalSignal],
    hotspots: dict[str, int],
    blast: dict[str, int],
) -> dict[str, Any]:
    """Assemble the per-result properties dict from available data sources.

    Only keys whose source data is present are emitted. This keeps the SARIF
    output lean and prevents propagating nullness downstream.

    Args:
        file_path: Repo-relative path extracted from the SARIF result.
        temporal: Mapping from path to :class:`FileTemporalSignal`.
        hotspots: Mapping from path to 1-indexed churn rank.
        blast: Mapping from area name to blast radius.

    Returns:
        Properties dict for the result, possibly empty.
    """
    props: dict[str, Any] = {}

    if file_path in hotspots:
        props[f"{_NS}.churn_rank"] = hotspots[file_path]
    elif temporal:
        rank = churn_rank_from_signals(temporal, file_path)
        if rank > 0:
            props[f"{_NS}.churn_rank"] = rank

    signal = temporal.get(file_path)
    if signal is not None:
        props[f"{_NS}.temporal_fix_density"] = signal.fix_density
        props[f"{_NS}.test_ratio"] = signal.test_ratio
        props[f"{_NS}.decayed_churn"] = signal.decayed_churn
        props[f"{_NS}.bus_factor"] = signal.bus_factor

    if blast:
        # Match path to area by prefix (e.g. "src/codeprobe/auth/x.py" -> "auth").
        for area, radius in blast.items():
            if area and area in file_path:
                props[f"{_NS}.blast_radius"] = radius
                break

    return props


__all__ = ["enrich_with_properties"]
