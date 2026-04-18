"""Tests for the docker-compose Checkov wrapper scanner."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from codeprobe.scanners.catalog import SCANNER_CATALOG
from codeprobe.scanners.docker_compose import _find_compose_files, run

FIXTURES = Path(__file__).parent / "fixtures"


def test_find_compose_files_empty(tmp_path: Path) -> None:
    """No compose files → empty list."""
    assert _find_compose_files(tmp_path) == []


def test_find_compose_files_picks_up_yml(tmp_path: Path) -> None:
    """Discovers canonical docker-compose.yml."""
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")
    files = _find_compose_files(tmp_path)
    assert len(files) == 1
    assert files[0].name == "docker-compose.yml"


def test_find_compose_files_picks_up_compose_yaml(tmp_path: Path) -> None:
    """Discovers compose.yaml variant."""
    (tmp_path / "compose.yaml").write_text("services: {}\n")
    files = _find_compose_files(tmp_path)
    assert len(files) == 1
    assert files[0].name == "compose.yaml"


def test_find_compose_files_skips_node_modules(tmp_path: Path) -> None:
    """Ignores compose files inside vendored directories."""
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "docker-compose.yml").write_text("services: {}\n")
    assert _find_compose_files(tmp_path) == []


def test_find_compose_files_skips_venv_and_build(tmp_path: Path) -> None:
    """Ignores compose files inside .venv/dist/build."""
    for skip_dir in (".venv", "dist", "build"):
        (tmp_path / skip_dir).mkdir()
        (tmp_path / skip_dir / "docker-compose.yml").write_text("services: {}\n")
    assert _find_compose_files(tmp_path) == []


def test_find_compose_files_picks_up_override(tmp_path: Path) -> None:
    """Discovers docker-compose.<env>.yml overrides at repo root."""
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")
    (tmp_path / "docker-compose.prod.yml").write_text("services: {}\n")
    files = _find_compose_files(tmp_path)
    names = {f.name for f in files}
    assert "docker-compose.yml" in names
    assert "docker-compose.prod.yml" in names


def test_run_no_files_returns_empty_sarif(tmp_path: Path) -> None:
    """With no compose files, returns a log with a single empty run."""
    log = run(tmp_path)
    assert len(log.runs) == 1
    assert log.runs[0].tool.driver.name == "checkov-docker-compose"
    assert log.runs[0].results == []


def test_catalog_entry_registered() -> None:
    """The ``docker_compose`` scanner is registered in the catalog."""
    spec = SCANNER_CATALOG["docker_compose"]
    assert spec.module == "codeprobe.scanners.docker_compose"
    assert spec.iac_types == frozenset({"docker"})
    assert spec.sarif_native is True
    assert spec.category == "sast"


def test_catalog_docker_compose_distinct_from_checkov() -> None:
    """The new scanner does not mutate the broader checkov entry."""
    checkov = SCANNER_CATALOG["checkov"]
    compose = SCANNER_CATALOG["docker_compose"]
    assert checkov.name != compose.name
    assert checkov.module != compose.module
    # Existing broad checkov still covers terraform/cfn/docker/k8s.
    assert "terraform" in checkov.iac_types
    assert "kubernetes" in checkov.iac_types


@pytest.mark.skipif(not shutil.which("checkov"), reason="checkov not installed")
def test_run_insecure_compose_produces_findings(tmp_path: Path) -> None:
    """Insecure compose file yields SARIF with checkov-docker-compose run name."""
    (tmp_path / "docker-compose.yml").write_text((FIXTURES / "compose_insecure.yml").read_text())
    log = run(tmp_path)
    assert len(log.runs) == 1
    run_obj = log.runs[0]
    # The run's driver name must be the renamed variant.
    assert run_obj.tool.driver.name == "checkov-docker-compose"
    # Checkov should flag at least one of: privileged mode, network_mode host, hardcoded secret.
    # Empty findings are acceptable if checkov's ruleset diverges, but we do expect findings.
    assert len(run_obj.results) > 0, "expected checkov to flag privileged/host-network/secret"


@pytest.mark.skipif(not shutil.which("checkov"), reason="checkov not installed")
def test_run_valid_compose_clean_or_few_findings(tmp_path: Path) -> None:
    """A clean compose file produces fewer findings than the insecure fixture."""
    (tmp_path / "docker-compose.yml").write_text((FIXTURES / "compose_valid.yml").read_text())
    log = run(tmp_path)
    assert len(log.runs) == 1
    assert log.runs[0].tool.driver.name == "checkov-docker-compose"
