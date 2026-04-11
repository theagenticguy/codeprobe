"""Tests for bootstrap CI stage."""

from __future__ import annotations

from pathlib import Path

from codeprobe.bootstrap import BootstrapStage
from codeprobe.bootstrap.ci import run_ci_stage


class TestRunCiStage:
    def test_creates_github_workflow(self, tmp_path: Path) -> None:
        result = run_ci_stage(tmp_path, ci_provider="github")

        assert result.status == "created"
        assert result.stage == BootstrapStage.CI
        workflow = tmp_path / ".github" / "workflows" / "codeprobe-analysis.yml"
        assert workflow.exists()
        assert "codeprobe" in workflow.read_text().lower()

    def test_creates_gitlab_ci(self, tmp_path: Path) -> None:
        result = run_ci_stage(tmp_path, ci_provider="gitlab")

        assert result.status == "created"
        gitlab_ci = tmp_path / ".codeprobe-ci.yml"
        assert gitlab_ci.exists()

    def test_creates_both_providers(self, tmp_path: Path) -> None:
        result = run_ci_stage(tmp_path, ci_provider="both")

        assert result.status == "created"
        assert len(result.files) == 2

    def test_skips_existing_files(self, tmp_path: Path) -> None:
        workflows_dir = tmp_path / ".github" / "workflows"
        workflows_dir.mkdir(parents=True)
        (workflows_dir / "codeprobe-analysis.yml").write_text("existing")
        result = run_ci_stage(tmp_path, ci_provider="github")

        assert result.status == "skipped"

    def test_force_overwrites(self, tmp_path: Path) -> None:
        workflows_dir = tmp_path / ".github" / "workflows"
        workflows_dir.mkdir(parents=True)
        (workflows_dir / "codeprobe-analysis.yml").write_text("existing")
        result = run_ci_stage(tmp_path, ci_provider="github", force=True)

        assert result.status == "created"
        content = (workflows_dir / "codeprobe-analysis.yml").read_text()
        assert content != "existing"
