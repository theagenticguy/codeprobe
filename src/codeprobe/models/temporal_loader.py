"""Loader for ``.codeprobe/git_temporal.json`` into typed models.

The temporal JSON is produced during ``codeprobe index`` by
:func:`codeprobe.tools.git.compute_temporal_signals`. Downstream code
(verdict engine, risk profiling) consumes it through
:func:`load_temporal_signals` which returns a mapping of ``path -> FileTemporalSignal``.

The verdict engine (W2D) will call this to enrich ``AreaRiskProfile.churn_rank``
and ``.test_coverage`` with actual computed values instead of defaults.
"""

from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from .output import FileTemporalSignal


def load_temporal_signals(path: str | Path) -> dict[str, FileTemporalSignal]:
    """Load git_temporal.json and return a path-indexed signal map.

    Returns an empty dict on any failure (missing file, parse error,
    schema mismatch) so callers can degrade gracefully.

    Args:
        path: Filesystem path to ``git_temporal.json``.

    Returns:
        Mapping from relative file path to :class:`FileTemporalSignal`.

    Example:
        >>> signals = load_temporal_signals(".codeprobe/git_temporal.json")
        >>> signals["src/codeprobe/indexer.py"].bus_factor
        2
    """
    p = Path(path)
    if not p.exists():
        return {}

    try:
        raw = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError) as e:
        logger.debug(f"Failed to parse temporal artifact {p}: {e}")
        return {}

    files = raw.get("files", []) if isinstance(raw, dict) else []
    result: dict[str, FileTemporalSignal] = {}
    for entry in files:
        if not isinstance(entry, dict):
            continue
        try:
            signal = FileTemporalSignal(**entry)
        except (ValueError, TypeError) as e:
            logger.debug(f"Skipping malformed temporal entry: {e}")
            continue
        result[signal.path] = signal
    return result


def churn_rank_from_signals(
    signals: dict[str, FileTemporalSignal],
    path: str,
) -> int:
    """Compute a 1-based churn rank for ``path`` relative to its peers.

    Ranks files by ``decayed_churn`` (descending). Returns 0 if the path
    is absent from the signals mapping or if the mapping is empty.

    Args:
        signals: Mapping from path to :class:`FileTemporalSignal`.
        path: File path to rank.

    Returns:
        1-based rank position (1 = highest churn), or 0 when unknown.
    """
    if not signals or path not in signals:
        return 0
    ordered = sorted(
        signals.values(),
        key=lambda s: s.decayed_churn,
        reverse=True,
    )
    for idx, sig in enumerate(ordered, start=1):
        if sig.path == path:
            return idx
    return 0


def test_coverage_label_from_signals(
    signals: dict[str, FileTemporalSignal],
    path: str,
) -> str:
    """Derive a coarse test_coverage label from a file's test_ratio.

    Thresholds are deliberately conservative because ``test_ratio`` is a
    commit-pairing heuristic, not branch coverage:

    - ``>= 0.6`` -> ``"high"``
    - ``>= 0.3`` -> ``"medium"``
    - ``>  0.0`` -> ``"low"``
    - else        -> ``"none"``

    Args:
        signals: Mapping from path to :class:`FileTemporalSignal`.
        path: File path to evaluate.

    Returns:
        One of ``"high"``, ``"medium"``, ``"low"``, ``"none"``.
    """
    sig = signals.get(path)
    if sig is None:
        return "none"
    _high, _med = 0.6, 0.3
    if sig.test_ratio >= _high:
        return "high"
    if sig.test_ratio >= _med:
        return "medium"
    if sig.test_ratio > 0.0:
        return "low"
    return "none"


__all__ = [
    "churn_rank_from_signals",
    "load_temporal_signals",
    "test_coverage_label_from_signals",
]
