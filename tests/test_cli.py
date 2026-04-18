"""Tests for CLI commands and helper functions."""

from __future__ import annotations

import io
import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest

from codeprobe.cli import _preflight_check, _print_tool_group, app, verdict
from codeprobe.models.output import (
    ChangeVerdict,
    IndexFreshness,
    VerdictResponse,
)

if TYPE_CHECKING:
    from pathlib import Path


class TestPreflightCheck:
    """Tests for _preflight_check tool detection."""

    def test_all_tools_available(self):
        """When all tools are on PATH, every entry is available=True."""
        with patch("shutil.which", return_value="/usr/bin/fake"):
            result = _preflight_check()

        for name, info in result.items():
            assert info["available"] is True, f"{name} should be available"

    def test_no_tools_available(self):
        """When nothing is on PATH, every entry is available=False."""
        with patch("shutil.which", return_value=None):
            result = _preflight_check()

        for name, info in result.items():
            assert info["available"] is False, f"{name} should be unavailable"

    def test_partial_tools(self):
        """Selective tool availability is reported correctly."""

        def selective_which(cmd: str) -> str | None:
            return "/usr/bin/rg" if cmd == "rg" else None

        with patch("shutil.which", side_effect=selective_which):
            result = _preflight_check()

        assert result["ripgrep"]["available"] is True
        assert result["semgrep"]["available"] is False
        assert result["gitnexus"]["available"] is False

    def test_returns_expected_groups(self):
        """All tools are classified into known groups."""
        with patch("shutil.which", return_value=None):
            result = _preflight_check()

        groups = {info["group"] for info in result.values()}
        assert groups == {"core", "analysis", "security"}

    def test_returns_package_info(self):
        """Each tool entry includes a package hint."""
        with patch("shutil.which", return_value=None):
            result = _preflight_check()

        for name, info in result.items():
            assert "package" in info, f"{name} missing package field"
            assert isinstance(info["package"], str)


class TestPrintToolGroup:
    """Tests for _print_tool_group display helper."""

    def test_returns_true_when_all_available(self, capsys):
        """Returns True when all tools in the group are available."""
        preflight = {
            "rg": {"available": True, "package": "ripgrep", "group": "core"},
            "gitnexus": {"available": True, "package": "gitnexus (npm)", "group": "core"},
            "semgrep": {"available": True, "package": "semgrep (pip)", "group": "analysis"},
        }
        ok = _print_tool_group(preflight, "Core tools", "core", is_required=True)
        assert ok is True

    def test_returns_false_when_missing(self, capsys):
        """Returns False when a tool in the group is unavailable."""
        preflight = {
            "rg": {"available": True, "package": "ripgrep", "group": "core"},
            "gitnexus": {"available": False, "package": "gitnexus (npm)", "group": "core"},
        }
        ok = _print_tool_group(preflight, "Core tools", "core", is_required=True)
        assert ok is False

    def test_ignores_other_groups(self, capsys):
        """Only checks tools belonging to the requested group."""
        preflight = {
            "rg": {"available": True, "package": "ripgrep", "group": "core"},
            "semgrep": {"available": False, "package": "semgrep", "group": "analysis"},
        }
        ok = _print_tool_group(preflight, "Core tools", "core", is_required=True)
        assert ok is True


class TestCheckCommand:
    """Tests for the 'check' command."""

    def test_check_all_available_exits_ok(self, capsys):
        """check command succeeds when all tools are available."""
        with patch("codeprobe.cli._preflight_check") as mock_pf:
            mock_pf.return_value = {
                "rg": {"available": True, "package": "ripgrep", "group": "core"},
                "gitnexus": {"available": True, "package": "gitnexus (npm)", "group": "core"},
                "repomix": {"available": True, "package": "repomix (npm)", "group": "core"},
                "npx": {"available": True, "package": "Node.js", "group": "core"},
                "semgrep": {"available": True, "package": "semgrep", "group": "analysis"},
                "ruff": {"available": True, "package": "ruff", "group": "analysis"},
                "ty": {"available": True, "package": "ty", "group": "analysis"},
                "radon": {"available": True, "package": "radon", "group": "analysis"},
                "vulture": {"available": True, "package": "vulture", "group": "analysis"},
                "pipdeptree": {"available": True, "package": "pipdeptree", "group": "analysis"},
                "betterleaks": {"available": True, "package": "betterleaks", "group": "security"},
                "bandit": {"available": True, "package": "bandit", "group": "security"},
                "osv-scanner": {"available": True, "package": "osv-scanner", "group": "security"},
            }
            # Should not raise SystemExit
            from codeprobe.cli import check

            check()

    def test_check_missing_core_exits_1(self):
        """check command exits with code 1 when required core tools are missing."""
        with patch("codeprobe.cli._preflight_check") as mock_pf:
            mock_pf.return_value = {
                "rg": {"available": False, "package": "ripgrep", "group": "core"},
                "gitnexus": {"available": False, "package": "gitnexus (npm)", "group": "core"},
                "repomix": {"available": False, "package": "repomix (npm)", "group": "core"},
                "npx": {"available": False, "package": "Node.js", "group": "core"},
                "semgrep": {"available": False, "package": "semgrep", "group": "analysis"},
                "ruff": {"available": False, "package": "ruff", "group": "analysis"},
                "ty": {"available": False, "package": "ty", "group": "analysis"},
                "radon": {"available": False, "package": "radon", "group": "analysis"},
                "vulture": {"available": False, "package": "vulture", "group": "analysis"},
                "pipdeptree": {"available": False, "package": "pipdeptree", "group": "analysis"},
                "betterleaks": {"available": False, "package": "betterleaks", "group": "security"},
                "bandit": {"available": False, "package": "bandit", "group": "security"},
                "osv-scanner": {"available": False, "package": "osv-scanner", "group": "security"},
            }
            from codeprobe.cli import check

            with pytest.raises(SystemExit) as exc_info:
                check()
            assert exc_info.value.code == 1

    def test_check_only_optional_missing_no_exit(self, capsys):
        """check command does not exit with error when only optional tools are missing."""
        with patch("codeprobe.cli._preflight_check") as mock_pf:
            mock_pf.return_value = {
                "rg": {"available": True, "package": "ripgrep", "group": "core"},
                "gitnexus": {"available": True, "package": "gitnexus (npm)", "group": "core"},
                "repomix": {"available": True, "package": "repomix (npm)", "group": "core"},
                "npx": {"available": True, "package": "Node.js", "group": "core"},
                "semgrep": {"available": False, "package": "semgrep", "group": "analysis"},
                "ruff": {"available": False, "package": "ruff", "group": "analysis"},
                "ty": {"available": False, "package": "ty", "group": "analysis"},
                "radon": {"available": False, "package": "radon", "group": "analysis"},
                "vulture": {"available": False, "package": "vulture", "group": "analysis"},
                "pipdeptree": {"available": False, "package": "pipdeptree", "group": "analysis"},
                "betterleaks": {"available": False, "package": "betterleaks", "group": "security"},
                "bandit": {"available": False, "package": "bandit", "group": "security"},
                "osv-scanner": {"available": False, "package": "osv-scanner", "group": "security"},
            }
            from codeprobe.cli import check

            # Should not raise SystemExit — only optional tools missing
            check()


class TestAppInstantiation:
    """Smoke tests for the cyclopts App."""

    def test_app_exists(self):
        """The CLI app can be imported and has expected commands."""
        assert app is not None
        assert app.name == ("codeprobe",)

    def test_app_has_commands(self):
        """App registers the expected command set."""
        # cyclopts stores command names as tuples
        command_names = {cmd.name[0] if isinstance(cmd.name, tuple) else cmd.name for cmd in app._commands.values()}
        assert "index" in command_names
        assert "scan" in command_names
        assert "check" in command_names
        assert "ci-init" in command_names


def _make_verdict_response(
    tier: str = "single_review",
    exit_code: int = 1,
    *,
    should_block: bool = False,
) -> VerdictResponse:
    """Build a VerdictResponse fixture with the given tier."""
    change = ChangeVerdict(
        verdict=tier,  # type: ignore[arg-type]
        confidence=0.85,
        files_changed=["src/a.py", "src/b.py"],
        blast_radius=7,
        affected_communities=["core"],
        reasoning_chain=[f"VERDICT: {tier} (confidence=0.85)"],
    )
    return VerdictResponse(
        verdict=change,
        index_freshness=IndexFreshness(freshness="current"),
        exit_code=exit_code,
        should_block=should_block,
        review_comment_markdown=f"## Codeprobe Verdict: `{tier}`\n",
        github_labels=[],
    )


class TestVerdictCommand:
    """Tests for the 'verdict' command."""

    def test_verdict_command_registered(self):
        """verdict is registered as a cyclopts command."""
        command_names = {cmd.name[0] if isinstance(cmd.name, tuple) else cmd.name for cmd in app._commands.values()}
        assert "verdict" in command_names

    def test_verdict_invalid_path(self, tmp_path: Path):
        """verdict exits with code 1 when path is not a directory."""
        bad_path = tmp_path / "does-not-exist"
        with pytest.raises(SystemExit) as exc_info:
            verdict(bad_path)
        assert exc_info.value.code == 1

    def test_verdict_exit_code_flag_maps_to_tier(self, tmp_path: Path, capsys):
        """With --exit-code, a 'block' verdict exits with code 3."""
        response = _make_verdict_response(tier="block", exit_code=3, should_block=True)
        with (
            patch("codeprobe.verdict.compute_verdict", return_value=response),
            patch("codeprobe.temporal.persist_risk_snapshot"),
            pytest.raises(SystemExit) as exc_info,
        ):
            verdict(tmp_path, exit_code=True, snapshot=False, output_format="summary")
        assert exc_info.value.code == 3

    def test_verdict_exit_code_disabled_returns_zero(self, tmp_path: Path, capsys):
        """Without --exit-code, the command does not raise SystemExit even for 'block'."""
        response = _make_verdict_response(tier="block", exit_code=3, should_block=True)
        with (
            patch("codeprobe.verdict.compute_verdict", return_value=response),
            patch("codeprobe.temporal.persist_risk_snapshot"),
        ):
            # Should not raise SystemExit
            verdict(tmp_path, exit_code=False, snapshot=False, output_format="summary")

    def test_verdict_snapshot_invoked(self, tmp_path: Path, capsys):
        """persist_risk_snapshot is called when snapshot=True, skipped when False."""
        response = _make_verdict_response(tier="auto_merge", exit_code=0)
        with (
            patch("codeprobe.verdict.compute_verdict", return_value=response),
            patch("codeprobe.temporal.persist_risk_snapshot") as mock_snap,
        ):
            verdict(tmp_path, snapshot=True, output_format="summary")
            assert mock_snap.call_count == 1

        with (
            patch("codeprobe.verdict.compute_verdict", return_value=response),
            patch("codeprobe.temporal.persist_risk_snapshot") as mock_snap_off,
        ):
            verdict(tmp_path, snapshot=False, output_format="summary")
            assert mock_snap_off.call_count == 0

    def test_verdict_snapshot_failure_is_swallowed(self, tmp_path: Path, capsys):
        """A failing snapshot does not prevent verdict output."""
        response = _make_verdict_response(tier="auto_merge", exit_code=0)
        mock_snap = MagicMock(side_effect=RuntimeError("snapshot boom"))
        with (
            patch("codeprobe.verdict.compute_verdict", return_value=response),
            patch("codeprobe.temporal.persist_risk_snapshot", mock_snap),
        ):
            # Should not raise
            verdict(tmp_path, snapshot=True, output_format="summary")
        assert mock_snap.call_count == 1

    def test_verdict_json_output_valid(self, tmp_path: Path, capsys):
        """JSON output parses and has the expected top-level keys."""
        response = _make_verdict_response(tier="single_review", exit_code=1)
        buf = io.StringIO()
        with (
            patch("codeprobe.verdict.compute_verdict", return_value=response),
            patch("codeprobe.temporal.persist_risk_snapshot"),
            patch("sys.stdout", buf),
        ):
            verdict(tmp_path, snapshot=False, output_format="json")

        payload = json.loads(buf.getvalue())
        assert "verdict" in payload
        assert "exit_code" in payload
        assert "index_freshness" in payload
        assert payload["exit_code"] == 1
        # Nested ChangeVerdict tier
        assert payload["verdict"]["verdict"] == "single_review"
