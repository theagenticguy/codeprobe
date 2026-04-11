"""Tests for bootstrap config stage."""

from __future__ import annotations

from pathlib import Path

from codeprobe.bootstrap import BootstrapStage
from codeprobe.bootstrap.config import generate_config_toml, run_config_stage
from codeprobe.detect import ProjectProfile
from codeprobe.scanners.catalog import SCANNER_CATALOG


def _make_profile(**kwargs: object) -> ProjectProfile:
    """Create a minimal ProjectProfile for testing."""
    defaults = {
        "languages": ["python"],
        "frameworks": ["pytest"],
        "iac_types": [],
        "manifest_files": ["pyproject.toml"],
        "src_dirs": {"src": "python"},
    }
    defaults.update(kwargs)
    return ProjectProfile(**defaults)


def _specs_for(names: list[str]) -> list:
    return [SCANNER_CATALOG[n] for n in names]


class TestGenerateConfigToml:
    def test_basic_python_project(self) -> None:
        profile = _make_profile()
        specs = _specs_for(["ruff", "ty", "betterleaks"])
        content = generate_config_toml(profile, specs)

        assert "[project]" in content
        assert 'languages = ["python"]' in content
        assert "[scanners]" in content
        assert "ruff" in content

    def test_empty_profile(self) -> None:
        profile = _make_profile(languages=[], frameworks=[], iac_types=[], src_dirs={})
        specs = _specs_for(["betterleaks"])
        content = generate_config_toml(profile, specs)

        assert "languages = []" in content
        assert "frameworks = []" in content
        assert "[src_dirs]" not in content

    def test_multi_language_profile(self) -> None:
        profile = _make_profile(languages=["python", "typescript"], iac_types=["docker"])
        specs = _specs_for(["ruff", "biome", "hadolint"])
        content = generate_config_toml(profile, specs)

        assert '"python"' in content
        assert '"typescript"' in content
        assert '"docker"' in content

    def test_src_dirs_included(self) -> None:
        profile = _make_profile(src_dirs={"src": "python", "frontend/src": "typescript"})
        specs = _specs_for(["ruff"])
        content = generate_config_toml(profile, specs)

        assert "[src_dirs]" in content
        assert 'src = "src"' in content
        assert 'frontend_src = "frontend/src"' in content


class TestRunConfigStage:
    def test_creates_config_file(self, tmp_path: Path) -> None:
        profile = _make_profile()
        specs = _specs_for(["ruff", "ty"])
        result = run_config_stage(tmp_path, profile, specs)

        assert result.status == "created"
        assert result.stage == BootstrapStage.CONFIG
        assert (tmp_path / ".codeprobe.toml").exists()

    def test_skips_existing_file(self, tmp_path: Path) -> None:
        (tmp_path / ".codeprobe.toml").write_text("existing")
        profile = _make_profile()
        specs = _specs_for(["ruff"])
        result = run_config_stage(tmp_path, profile, specs)

        assert result.status == "skipped"
        assert (tmp_path / ".codeprobe.toml").read_text() == "existing"

    def test_force_overwrites(self, tmp_path: Path) -> None:
        (tmp_path / ".codeprobe.toml").write_text("existing")
        profile = _make_profile()
        specs = _specs_for(["ruff"])
        result = run_config_stage(tmp_path, profile, specs, force=True)

        assert result.status == "created"
        assert "[project]" in (tmp_path / ".codeprobe.toml").read_text()
