"""Tests for bootstrap CLAUDE.md generation stage."""

from __future__ import annotations

from pathlib import Path

from codeprobe.bootstrap import BootstrapStage
from codeprobe.bootstrap.claude_md import render_claude_md_section, run_claude_md_stage
from codeprobe.detect import ProjectProfile
from codeprobe.scanners.catalog import SCANNER_CATALOG


def _make_profile(**kwargs: object) -> ProjectProfile:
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


class TestRenderClaudeMdSection:
    def test_contains_markers(self) -> None:
        profile = _make_profile()
        specs = _specs_for(["ruff", "ty"])
        content = render_claude_md_section(profile, specs)

        assert "<!-- codeprobe:start -->" in content
        assert "<!-- codeprobe:end -->" in content

    def test_contains_project_info(self) -> None:
        profile = _make_profile(languages=["python", "typescript"])
        specs = _specs_for(["ruff", "biome"])
        content = render_claude_md_section(profile, specs)

        assert "python" in content
        assert "typescript" in content

    def test_contains_scanner_names(self) -> None:
        profile = _make_profile()
        specs = _specs_for(["ruff", "ty", "betterleaks"])
        content = render_claude_md_section(profile, specs)

        assert "ruff" in content
        assert "ty" in content
        assert "betterleaks" in content

    def test_gitnexus_section_when_enabled(self) -> None:
        profile = _make_profile()
        specs = _specs_for(["ruff"])
        content = render_claude_md_section(profile, specs, has_gitnexus=True)

        assert "GitNexus" in content
        assert "impact" in content.lower()

    def test_no_gitnexus_section_when_disabled(self) -> None:
        profile = _make_profile()
        specs = _specs_for(["ruff"])
        content = render_claude_md_section(profile, specs, has_gitnexus=False)

        assert "GitNexus" not in content


class TestRunClaudeMdStage:
    def test_creates_new_file(self, tmp_path: Path) -> None:
        profile = _make_profile()
        specs = _specs_for(["ruff"])
        result = run_claude_md_stage(tmp_path, profile, specs)

        assert result.status == "created"
        assert result.stage == BootstrapStage.CLAUDE_MD
        assert (tmp_path / "CLAUDE.md").exists()
        content = (tmp_path / "CLAUDE.md").read_text()
        assert "<!-- codeprobe:start -->" in content

    def test_appends_to_existing_without_markers(self, tmp_path: Path) -> None:
        existing = "# My Project\n\nSome existing content."
        (tmp_path / "CLAUDE.md").write_text(existing)

        profile = _make_profile()
        specs = _specs_for(["ruff"])
        result = run_claude_md_stage(tmp_path, profile, specs)

        assert result.status == "merged"
        content = (tmp_path / "CLAUDE.md").read_text()
        assert "My Project" in content
        assert "<!-- codeprobe:start -->" in content

    def test_replaces_existing_section(self, tmp_path: Path) -> None:
        existing = (
            "# My Project\n\n"
            "<!-- codeprobe:start -->\nOLD CONTENT\n<!-- codeprobe:end -->\n\n"
            "# Other stuff"
        )
        (tmp_path / "CLAUDE.md").write_text(existing)

        profile = _make_profile()
        specs = _specs_for(["ruff", "ty"])
        result = run_claude_md_stage(tmp_path, profile, specs)

        assert result.status == "merged"
        content = (tmp_path / "CLAUDE.md").read_text()
        assert "OLD CONTENT" not in content
        assert "ruff" in content
        assert "Other stuff" in content

    def test_finds_claude_dir_file(self, tmp_path: Path) -> None:
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        (claude_dir / "CLAUDE.md").write_text("# Existing")

        profile = _make_profile()
        specs = _specs_for(["ruff"])
        result = run_claude_md_stage(tmp_path, profile, specs)

        assert result.status == "merged"
        assert ".claude/CLAUDE.md" in result.files[0]
