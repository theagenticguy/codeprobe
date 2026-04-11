"""Tests for bootstrap GitNexus stage."""

from __future__ import annotations

from unittest.mock import patch

from codeprobe.bootstrap import BootstrapStage
from codeprobe.bootstrap.gitnexus import run_gitnexus_stage


class TestRunGitnexusStage:
    def test_skips_when_no_npx(self, tmp_path):
        with patch("codeprobe.bootstrap.gitnexus.shutil.which", return_value=None):
            result = run_gitnexus_stage(tmp_path)

        assert result.status == "skipped"
        assert result.stage == BootstrapStage.GITNEXUS
        assert "npx" in result.message.lower() or "gitnexus" in result.message.lower()

    def test_handles_timeout(self, tmp_path):
        import subprocess

        with (
            patch("codeprobe.bootstrap.gitnexus.shutil.which", return_value="/usr/bin/npx"),
            patch(
                "codeprobe.bootstrap.gitnexus.subprocess.run",
                side_effect=subprocess.TimeoutExpired("npx", 180),
            ),
        ):
            result = run_gitnexus_stage(tmp_path)

        assert result.status == "failed"
        assert "timed out" in result.message.lower()

    def test_handles_nonzero_exit(self, tmp_path):
        mock_result = type("Result", (), {"returncode": 1, "stderr": "error message", "stdout": ""})()
        with (
            patch("codeprobe.bootstrap.gitnexus.shutil.which", return_value="/usr/bin/npx"),
            patch("codeprobe.bootstrap.gitnexus.subprocess.run", return_value=mock_result),
        ):
            result = run_gitnexus_stage(tmp_path)

        assert result.status == "failed"
        assert "error message" in result.message

    def test_success_creates_result(self, tmp_path):
        (tmp_path / ".gitnexus").mkdir()
        mock_result = type("Result", (), {"returncode": 0, "stderr": "", "stdout": ""})()
        with (
            patch("codeprobe.bootstrap.gitnexus.shutil.which", return_value="/usr/bin/npx"),
            patch("codeprobe.bootstrap.gitnexus.subprocess.run", return_value=mock_result),
        ):
            result = run_gitnexus_stage(tmp_path)

        assert result.status == "created"
        assert str(tmp_path / ".gitnexus") in result.files
