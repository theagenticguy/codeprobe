"""Scanner orchestrator -- runs all scanners and merges SARIF results.

Provides :func:`run_scanner` for running a single scanner by name and
:func:`run_all_scanners` for running all (or a subset of) registered
scanners in parallel via :class:`~concurrent.futures.ProcessPoolExecutor`.

Scanner selection now uses :mod:`codeprobe.scanners.catalog` and
:mod:`codeprobe.detect` for config-driven multi-language support.
"""

from __future__ import annotations

import importlib
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from loguru import logger

from codeprobe.sarif import SarifLog, merge_sarif, new_run
from codeprobe.scanners.catalog import SCANNER_CATALOG, select_scanners
from codeprobe.scanners.enrichment import enrich_with_properties

# Backward-compatible alias -- code that imported SCANNER_REGISTRY from runner
# still works. Maps name -> (module_path, needs_src_dir).
SCANNER_REGISTRY: dict[str, tuple[str, bool]] = {
    name: (spec.module, spec.needs_src_dir) for name, spec in SCANNER_CATALOG.items()
}


def run_scanner(name: str, repo_path: Path, src_dir: str = "src/") -> SarifLog:
    """Run a single scanner by name.

    Args:
        name: Scanner name (must exist in :data:`SCANNER_CATALOG`).
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (for scanners that accept it).

    Returns:
        SarifLog produced by the scanner.

    Raises:
        KeyError: If *name* is not in the catalog.
    """
    if name not in SCANNER_CATALOG:
        msg = f"Unknown scanner: {name!r}. Available: {sorted(SCANNER_CATALOG)}"
        raise KeyError(msg)

    spec = SCANNER_CATALOG[name]
    module = importlib.import_module(spec.module)

    if spec.needs_src_dir:
        return module.run(repo_path, src_dir)
    return module.run(repo_path)


def _run_scanner_wrapper(name: str, repo_path: str, src_dir: str) -> SarifLog:
    """Wrapper for ProcessPoolExecutor -- all args must be picklable.

    Args:
        name: Scanner name.
        repo_path: Repository path as string (Path is not always picklable across processes).
        src_dir: Source directory.

    Returns:
        SarifLog produced by the scanner.
    """
    try:
        return run_scanner(name, Path(repo_path), src_dir)
    except Exception as exc:  # noqa: BLE001
        logger.error("Scanner {!r} failed: {}", name, exc)
        return SarifLog(runs=[new_run(name)])


def _resolve_scanner_names(
    repo_path: Path,
    scanners: list[str] | None,
) -> list[str]:
    """Resolve which scanners to run via detection + config.

    If *scanners* is provided (explicit CLI list), use those directly.
    Otherwise: detect the project profile, load ``.codeprobe.toml`` config,
    and select scanners. Falls back to all scanners if detection fails.

    Args:
        repo_path: Root of the repository.
        scanners: Explicit scanner list from CLI (``--scanners`` flag).

    Returns:
        Ordered list of scanner names to run.
    """
    # Explicit list from CLI -- use as-is
    if scanners is not None:
        return scanners

    # Try config-driven selection
    try:
        from codeprobe.config import load_project_config
        from codeprobe.detect import detect_project

        profile = detect_project(repo_path)
        config = load_project_config(repo_path)

        scanner_config = config.get("scanners", {})
        disabled = scanner_config.get("disabled", None)
        extra = scanner_config.get("extra", None)
        explicit = scanner_config.get("explicit", None)

        specs = select_scanners(profile, disabled=disabled, extra=extra, explicit=explicit)
        if specs:
            return [s.name for s in specs]
    except Exception as exc:  # noqa: BLE001
        logger.debug("Config-driven scanner selection failed, falling back to all: {}", exc)

    # Fallback: run all scanners (preserves original behavior)
    return list(SCANNER_CATALOG)


def run_all_scanners(
    repo_path: Path,
    src_dir: str = "src/",
    *,
    scanners: list[str] | None = None,
) -> SarifLog:
    """Run all (or specified) scanners and merge SARIF results.

    Scanners execute in parallel via :class:`~concurrent.futures.ProcessPoolExecutor`.
    Progress is printed to stderr as each scanner completes.

    When no explicit *scanners* list is given, selection is driven by
    project detection and ``.codeprobe.toml`` config. Falls back to
    running all scanners when detection fails.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (for scanners that accept it).
        scanners: Optional list of scanner names to run. If ``None``,
            scanners are auto-selected based on project profile + config.

    Returns:
        A merged SarifLog combining results from all scanners.
    """
    names = _resolve_scanner_names(repo_path, scanners)

    # Validate all names before launching workers.
    unknown = set(names) - set(SCANNER_CATALOG)
    if unknown:
        msg = f"Unknown scanner(s): {sorted(unknown)}. Available: {sorted(SCANNER_CATALOG)}"
        raise KeyError(msg)

    results: list[SarifLog] = []
    total = len(names)

    print(f"Running {total} scanner(s): {', '.join(names)}", file=sys.stderr)

    with ProcessPoolExecutor() as pool:
        future_to_name = {pool.submit(_run_scanner_wrapper, name, str(repo_path), src_dir): name for name in names}

        for future in as_completed(future_to_name):
            name = future_to_name[future]
            try:
                sarif_log = future.result()
                finding_count = sum(len(r.results) for r in sarif_log.runs)
                print(f"  [{name}] done -- {finding_count} finding(s)", file=sys.stderr)
                results.append(sarif_log)
            except Exception as exc:  # noqa: BLE001
                print(f"  [{name}] FAILED -- {exc}", file=sys.stderr)
                results.append(SarifLog(runs=[new_run(name)]))

    merged = merge_sarif(*results) if results else SarifLog()
    total_findings = sum(len(r.results) for r in merged.runs)
    print(f"All scanners complete -- {total_findings} total finding(s)", file=sys.stderr)

    try:
        merged = enrich_with_properties(merged, repo_path)
    except Exception as exc:  # noqa: BLE001 -- enrichment must never fail a scan
        logger.warning("SARIF enrichment failed; returning unenriched log: {}", exc)

    return merged
