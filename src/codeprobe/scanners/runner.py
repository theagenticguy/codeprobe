"""Scanner orchestrator — runs all scanners and merges SARIF results.

Provides :func:`run_scanner` for running a single scanner by name and
:func:`run_all_scanners` for running all (or a subset of) registered
scanners in parallel via :class:`~concurrent.futures.ProcessPoolExecutor`.
"""

from __future__ import annotations

import importlib
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from loguru import logger

from codeprobe.sarif import SarifLog, merge_sarif, new_run

# Registry mapping scanner name → (module path, needs_src_dir).
# Scanners with needs_src_dir=True accept a ``src_dir`` parameter;
# those with False only take ``repo_path``.
SCANNER_REGISTRY: dict[str, tuple[str, bool]] = {
    "ruff": ("codeprobe.scanners.ruff", True),
    "ty": ("codeprobe.scanners.ty", True),
    "semgrep": ("codeprobe.scanners.semgrep", True),
    "bandit": ("codeprobe.scanners.bandit", True),
    "betterleaks": ("codeprobe.scanners.betterleaks", False),
    "osv": ("codeprobe.scanners.osv", False),
    "vulture": ("codeprobe.scanners.vulture", True),
    "radon": ("codeprobe.scanners.radon", True),
    "gitnexus": ("codeprobe.scanners.gitnexus", False),
}


def run_scanner(name: str, repo_path: Path, src_dir: str = "src/") -> SarifLog:
    """Run a single scanner by name.

    Args:
        name: Scanner name (must exist in :data:`SCANNER_REGISTRY`).
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (for scanners that accept it).

    Returns:
        SarifLog produced by the scanner.

    Raises:
        KeyError: If *name* is not in the registry.
    """
    if name not in SCANNER_REGISTRY:
        msg = f"Unknown scanner: {name!r}. Available: {sorted(SCANNER_REGISTRY)}"
        raise KeyError(msg)

    module_path, needs_src_dir = SCANNER_REGISTRY[name]
    module = importlib.import_module(module_path)

    if needs_src_dir:
        return module.run(repo_path, src_dir)
    return module.run(repo_path)


def _run_scanner_wrapper(name: str, repo_path: str, src_dir: str) -> SarifLog:
    """Wrapper for ProcessPoolExecutor — all args must be picklable.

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


def run_all_scanners(
    repo_path: Path,
    src_dir: str = "src/",
    *,
    scanners: list[str] | None = None,
) -> SarifLog:
    """Run all (or specified) scanners and merge SARIF results.

    Scanners execute in parallel via :class:`~concurrent.futures.ProcessPoolExecutor`.
    Progress is printed to stderr as each scanner completes.

    Args:
        repo_path: Root of the repository to scan.
        src_dir: Subdirectory to scan (for scanners that accept it).
        scanners: Optional list of scanner names to run. If ``None``, all
            registered scanners are executed.

    Returns:
        A merged SarifLog combining results from all scanners.
    """
    names = scanners if scanners is not None else list(SCANNER_REGISTRY)

    # Validate all names before launching workers.
    unknown = set(names) - set(SCANNER_REGISTRY)
    if unknown:
        msg = f"Unknown scanner(s): {sorted(unknown)}. Available: {sorted(SCANNER_REGISTRY)}"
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
                print(f"  [{name}] done — {finding_count} finding(s)", file=sys.stderr)
                results.append(sarif_log)
            except Exception as exc:  # noqa: BLE001
                print(f"  [{name}] FAILED — {exc}", file=sys.stderr)
                results.append(SarifLog(runs=[new_run(name)]))

    merged = merge_sarif(*results) if results else SarifLog()
    total_findings = sum(len(r.results) for r in merged.runs)
    print(f"All scanners complete — {total_findings} total finding(s)", file=sys.stderr)
    return merged
