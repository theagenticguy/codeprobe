"""Tests for the OpenAPI/Swagger Spectral wrapper scanner."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from codeprobe.scanners.openapi import _find_openapi_files, _looks_like_openapi, run

FIXTURES = Path(__file__).parent / "fixtures"


def test_looks_like_openapi_v3() -> None:
    """OpenAPI 3.1 spec is detected by the heuristic."""
    assert _looks_like_openapi(FIXTURES / "openapi_valid.yaml")


def test_looks_like_swagger_v2() -> None:
    """Swagger 2.0 spec is detected by the heuristic."""
    assert _looks_like_openapi(FIXTURES / "swagger_valid.yaml")


def test_looks_like_openapi_ignores_random_yaml(tmp_path: Path) -> None:
    """A random YAML file (e.g. k8s manifest) is not mistaken for an OpenAPI spec."""
    p = tmp_path / "random.yaml"
    p.write_text("name: foo\nkind: whatever\n")
    assert not _looks_like_openapi(p)


def test_looks_like_openapi_json(tmp_path: Path) -> None:
    """Top-of-file JSON with ``\"openapi\":`` key is detected."""
    p = tmp_path / "api.json"
    p.write_text('{\n  "openapi": "3.1.0",\n  "info": {}\n}\n')
    assert _looks_like_openapi(p)


def test_looks_like_openapi_missing_file(tmp_path: Path) -> None:
    """A missing path is handled gracefully."""
    assert not _looks_like_openapi(tmp_path / "nope.yaml")


def test_find_openapi_root(tmp_path: Path) -> None:
    """A spec placed at the repo root is discovered."""
    (tmp_path / "openapi.yaml").write_text((FIXTURES / "openapi_valid.yaml").read_text())
    files = _find_openapi_files(tmp_path)
    assert len(files) == 1
    assert files[0].name == "openapi.yaml"


def test_find_openapi_under_docs_and_api(tmp_path: Path) -> None:
    """Specs under ``docs/`` and ``api/`` are discovered alongside the root."""
    (tmp_path / "openapi.yaml").write_text((FIXTURES / "openapi_valid.yaml").read_text())
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "swagger.yaml").write_text((FIXTURES / "swagger_valid.yaml").read_text())
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "v1.json").write_text('{"openapi": "3.0.0"}')
    files = _find_openapi_files(tmp_path)
    names = {f.name for f in files}
    assert names == {"openapi.yaml", "swagger.yaml", "v1.json"}


def test_find_openapi_skips_non_specs(tmp_path: Path) -> None:
    """Non-OpenAPI YAML at the root is filtered out."""
    (tmp_path / "config.yaml").write_text("name: foo\n")
    (tmp_path / "openapi.yaml").write_text((FIXTURES / "openapi_valid.yaml").read_text())
    files = _find_openapi_files(tmp_path)
    assert len(files) == 1
    assert files[0].name == "openapi.yaml"


def test_run_no_files_returns_empty_sarif(tmp_path: Path) -> None:
    """With no specs in the repo, ``run`` returns a well-formed empty SARIF."""
    log = run(tmp_path)
    assert len(log.runs) == 1
    assert log.runs[0].tool.driver.name == "spectral"
    assert log.runs[0].results == []


@pytest.mark.skipif(shutil.which("spectral") is None, reason="spectral not installed")
def test_run_invalid_openapi_produces_findings(tmp_path: Path) -> None:
    """Running spectral on an invalid spec yields at least one finding."""
    (tmp_path / "openapi.yaml").write_text((FIXTURES / "openapi_invalid.yaml").read_text())
    log = run(tmp_path)
    total = sum(len(r.results) for r in log.runs)
    assert total >= 1, "expected spectral to flag the invalid OpenAPI spec"


@pytest.mark.skipif(shutil.which("spectral") is None, reason="spectral not installed")
def test_run_valid_openapi_parses_cleanly(tmp_path: Path) -> None:
    """Running spectral on a valid spec returns a parseable SARIF log."""
    (tmp_path / "openapi.yaml").write_text((FIXTURES / "openapi_valid.yaml").read_text())
    log = run(tmp_path)
    assert len(log.runs) >= 1
    # Even a valid spec may trigger opinionated style rules; just confirm the
    # run is well-formed and the driver name is set.
    assert log.runs[0].tool.driver.name == "spectral"
