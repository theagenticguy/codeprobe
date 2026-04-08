"""Tests for CLI commands and helper functions."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from codeprobe.cli import _preflight_check, _print_tool_group, app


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
