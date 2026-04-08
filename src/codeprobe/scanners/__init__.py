"""Scanner modules for static analysis with SARIF output.

Each scanner wraps an external CLI tool (ruff, ty, semgrep, bandit,
betterleaks, osv-scanner, vulture, radon) and produces SARIF v2.1.0 output.

Tools with native SARIF support parse their output directly.
Tools without SARIF get their text/JSON output converted.
"""

from __future__ import annotations

from .runner import run_all_scanners, run_scanner

__all__ = ["run_all_scanners", "run_scanner"]
