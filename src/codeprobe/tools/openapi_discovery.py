"""Shared OpenAPI/Swagger file discovery helpers.

Used by both ``detect.py`` (to populate ``ProjectProfile.contracts``) and
``scanners/openapi.py`` (to enumerate files for ``spectral lint``). Kept in
``tools/`` so it has no intra-package imports beyond stdlib + pathlib.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

_SEARCH_SUBDIRS = ("", "docs", "api")
_EXTENSIONS = ("*.yaml", "*.yml", "*.json")


def openapi_kind(path: Path) -> str | None:
    """Return ``"openapi"`` for v3, ``"swagger"`` for v2, ``None`` otherwise.

    Reads up to the first 2 KB and checks for a top-level ``openapi:`` or
    ``swagger:`` key (YAML column 0, or JSON ``"openapi":`` / ``"swagger":``).

    Args:
        path: File to inspect.

    Returns:
        ``"openapi"`` if the file looks like an OpenAPI 3.x spec, ``"swagger"``
        if it looks like a Swagger 2.0 spec, otherwise ``None``.
    """
    try:
        with path.open(encoding="utf-8", errors="ignore") as f:
            chunk = f.read(2048)
    except OSError:
        return None
    has_openapi_json = '"openapi":' in chunk
    has_swagger_json = '"swagger":' in chunk
    has_openapi_yaml = any(line.strip().startswith("openapi:") for line in chunk.splitlines())
    has_swagger_yaml = any(line.strip().startswith("swagger:") for line in chunk.splitlines())
    if has_openapi_json or has_openapi_yaml:
        return "openapi"
    if has_swagger_json or has_swagger_yaml:
        return "swagger"
    return None


def find_openapi_files(repo_path: Path) -> list[Path]:
    """Discover OpenAPI/Swagger spec files under the repo root.

    Scans the repo root plus ``docs/`` and ``api/`` subdirectories for
    ``*.yaml``, ``*.yml``, and ``*.json`` files whose top-of-file content
    identifies them as OpenAPI 3.x or Swagger 2.0 specs.

    Args:
        repo_path: Root of the repository to scan.

    Returns:
        List of spec-file paths (may be empty).
    """
    candidates: list[Path] = []
    for sub in _SEARCH_SUBDIRS:
        d = repo_path / sub if sub else repo_path
        if not d.is_dir():
            continue
        for ext in _EXTENSIONS:
            candidates.extend(p for p in d.glob(ext) if openapi_kind(p) is not None)
    return candidates


def detect_contract_types(repo_path: Path) -> list[str]:
    """Return sorted list of contract types present in the repo.

    Args:
        repo_path: Root of the repository.

    Returns:
        Sorted list containing ``"openapi"``, ``"swagger"``, or both.
    """
    found: set[str] = set()
    for sub in _SEARCH_SUBDIRS:
        d = repo_path / sub if sub else repo_path
        if not d.is_dir():
            continue
        for ext in _EXTENSIONS:
            for p in d.glob(ext):
                kind = openapi_kind(p)
                if kind:
                    found.add(kind)
    return sorted(found)
