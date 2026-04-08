"""Command-line interface for codeprobe.

This module provides the main CLI entry point using cyclopts.

Example:
    $ codeprobe index /path/to/repo
    $ codeprobe scan /path/to/repo --output results.sarif
    $ codeprobe check
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Literal

from cyclopts import App, Parameter
from rich.console import Console

from codeprobe import __version__
from codeprobe.config import Settings, get_settings
from codeprobe.display import display_welcome

if TYPE_CHECKING:
    from codeprobe.sarif import SarifLog

console = Console()

app = App(
    name="codeprobe",
    help="A CLI tool for code context analysis.",
    version=__version__,
)


@app.default
def main(
    debug: Annotated[bool, Parameter(help="Enable debug mode.")] = False,
    output_format: Annotated[
        Literal["rich", "json", "plain"],
        Parameter(help="Output format: rich, json, plain."),
    ] = "rich",
) -> None:
    """Run the codeprobe CLI.

    This is the main entry point for the CLI. It loads settings from the
    environment and displays a welcome message with current configuration.

    Args:
        debug: Enable debug output for verbose logging and diagnostics.
        output_format: Format for output display. Supported values are
            "rich" (default), "json", or "plain".
    """
    settings = get_settings()
    if debug or output_format != "rich":
        settings = Settings(debug=debug, output_format=output_format)

    display_welcome(settings)


@app.command
def index(
    path: Annotated[
        Path,
        Parameter(help="Path to the repository to index."),
    ] = Path(),
    *,
    output_dir: Annotated[
        Path | None,
        Parameter(help="Output directory for the code graph. Defaults to <repo>/.codeprobe"),
    ] = None,
    quiet: Annotated[
        bool,
        Parameter(help="Suppress all output except errors."),
    ] = False,
) -> None:
    """Build a deterministic index without LLM calls.

    Faster and cheaper than full analysis. Runs GitNexus indexing, git
    analysis, and static scanners to produce artifacts for agent analysis.

    Example:
        $ codeprobe index /path/to/repo
        $ codeprobe index . --output-dir ./output
        $ codeprobe index . --quiet
    """
    import asyncio
    import sys

    from codeprobe.indexer import build_index

    repo_path = path.resolve()

    if not repo_path.exists():
        print(f"Error: Path does not exist: {repo_path}", file=sys.stderr)
        raise SystemExit(1)

    if not repo_path.is_dir():
        print(f"Error: Path is not a directory: {repo_path}", file=sys.stderr)
        raise SystemExit(1)

    asyncio.run(build_index(repo_path, output_dir, quiet))


@app.command
def scan(
    path: Annotated[
        Path,
        Parameter(help="Path to the repository to scan."),
    ] = Path(),
    *,
    src_dir: Annotated[
        str,
        Parameter(help="Source directory relative to repo root (for linters/type checkers)."),
    ] = "src/",
    output: Annotated[
        Path | None,
        Parameter(help="Output file path for SARIF results. Defaults to <repo>/.codeprobe/scan.sarif"),
    ] = None,
    scanners: Annotated[
        str,
        Parameter(
            help="Comma-separated list of scanners to run. "
            "Available: ruff,ty,semgrep,bandit,betterleaks,osv,vulture,radon,gitnexus. "
            "Defaults to all.",
        ),
    ] = "",
    output_format: Annotated[
        Literal["sarif", "summary"],
        Parameter(name="--format", help="Output format: sarif (full SARIF JSON) or summary (human-readable)."),
    ] = "summary",
) -> None:
    """Run static analysis scanners and produce SARIF output.

    Runs all available scanners (or a specified subset) against the repository
    and produces a merged SARIF v2.1.0 report. Tools with native SARIF support
    (ruff, semgrep, bandit, betterleaks, osv-scanner) output directly; others
    (ty, vulture, radon) have their output converted to SARIF.

    Example:
        $ codeprobe scan .
        $ codeprobe scan . --scanners ruff,ty,semgrep
        $ codeprobe scan . --format sarif --output results.sarif
        $ codeprobe scan /path/to/repo --src-dir src/
    """
    import sys

    from codeprobe.config import DEFAULT_OUTPUT_DIR
    from codeprobe.sarif import write_sarif
    from codeprobe.scanners import run_all_scanners

    repo_path = path.resolve()

    if not repo_path.is_dir():
        print(f"Error: Not a directory: {repo_path}", file=sys.stderr)
        raise SystemExit(1)

    scanner_list = [s.strip() for s in scanners.split(",") if s.strip()] or None

    console.print()
    console.print("[bold]Codeprobe Scanner[/bold]")
    console.print(f"  Repository: [cyan]{repo_path}[/cyan]")
    console.print(f"  Source dir: [cyan]{src_dir}[/cyan]")
    if scanner_list:
        console.print(f"  Scanners: [magenta]{', '.join(scanner_list)}[/magenta]")
    else:
        console.print("  Scanners: [magenta]all[/magenta]")
    console.print()

    sarif_log = run_all_scanners(repo_path, src_dir=src_dir, scanners=scanner_list)

    # Write SARIF output
    out_path = output or (repo_path / DEFAULT_OUTPUT_DIR / "scan.sarif")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    write_sarif(sarif_log, out_path)

    _display_scan_results(sarif_log, out_path, output_format)


def _display_scan_results(
    sarif_log: SarifLog,
    out_path: Path,
    output_format: str,
) -> None:
    """Display scan results as summary or raw SARIF JSON."""
    import sys

    total_results = sum(len(run.results) for run in sarif_log.runs)
    total_errors = sum(1 for run in sarif_log.runs for r in run.results if r.level == "error")
    total_warnings = sum(1 for run in sarif_log.runs for r in run.results if r.level == "warning")

    if output_format == "sarif":
        sys.stdout.write(sarif_log.model_dump_json(indent=2, by_alias=True, exclude_none=True))
        sys.stdout.write("\n")
    else:
        console.print("[bold]Scan Results:[/bold]")
        for run in sarif_log.runs:
            tool_name = run.tool.driver.name
            count = len(run.results)
            if count == 0:
                console.print(f"  [green]\u2713[/green] {tool_name}: 0 findings")
            else:
                errors = sum(1 for r in run.results if r.level == "error")
                warnings = sum(1 for r in run.results if r.level == "warning")
                notes = sum(1 for r in run.results if r.level == "note")
                parts = []
                if errors:
                    parts.append(f"[red]{errors} errors[/red]")
                if warnings:
                    parts.append(f"[yellow]{warnings} warnings[/yellow]")
                if notes:
                    parts.append(f"[dim]{notes} notes[/dim]")
                console.print(f"  [yellow]\u26a0[/yellow] {tool_name}: {', '.join(parts)}")

        console.print()
        console.print(f"  Total: {total_results} findings ({total_errors} errors, {total_warnings} warnings)")
        console.print(f"  SARIF: [cyan]{out_path}[/cyan]")

    if total_errors > 0:
        raise SystemExit(1)


@app.command(name="ci-init")
def ci_init(
    path: Annotated[
        Path,
        Parameter(help="Path to the repository where CI/CD workflows will be generated."),
    ] = Path(),
    *,
    provider: Annotated[
        Literal["github", "gitlab", "both"],
        Parameter(help="CI/CD provider: github (Actions), gitlab (CI), or both."),
    ] = "both",
) -> None:
    """Generate CI/CD workflow files for automated change verdicts.

    Creates workflow templates with three cadences:
    - Nightly full analysis (risk profiles, patterns, temporal snapshots)
    - On-merge incremental index (keeps structural graph current)
    - PR verdict (fast change analysis against cached context)

    Example:
        $ codeprobe ci-init .
        $ codeprobe ci-init . --provider github
    """
    repo_path = path.resolve()

    from codeprobe.ci import render_github_actions, render_gitlab_ci

    generated: list[str] = []

    if provider in ("github", "both"):
        workflows_dir = repo_path / ".github" / "workflows"
        workflows_dir.mkdir(parents=True, exist_ok=True)
        output_path = workflows_dir / "codeprobe-analysis.yml"
        output_path.write_text(render_github_actions())
        generated.append(str(output_path))
        console.print(f"  [green]Created[/green] {output_path}")

    if provider in ("gitlab", "both"):
        output_path = repo_path / ".codeprobe-ci.yml"
        output_path.write_text(render_gitlab_ci())
        generated.append(str(output_path))
        console.print(f"  [green]Created[/green] {output_path}")

    if generated:
        console.print()
        console.print(f"[green]Generated {len(generated)} CI/CD workflow file(s).[/green]")
    else:
        console.print("[yellow]No files generated.[/yellow]")


@app.command
def check() -> None:
    """Check availability of external tool dependencies.

    Verifies that all CLI tools used by the indexer and analysis pipeline
    are installed.

    Example:
        $ codeprobe check
    """
    preflight = _preflight_check()
    groups = [
        ("Core tools (required)", "core", True),
        ("Static analysis (optional, used by indexer)", "analysis", False),
        ("Security scanners (optional)", "security", False),
    ]

    all_ok = True
    required_ok = True
    for label, group, is_required in groups:
        group_ok = _print_tool_group(preflight, label, group, is_required)
        if not group_ok:
            all_ok = False
            if is_required:
                required_ok = False

    if all_ok:
        console.print("\n[green]All tools available.[/green]")
    elif required_ok:
        console.print("\n[yellow]Some optional tools are missing. Core analysis will work.[/yellow]")
    else:
        console.print("\n[red]Required tools are missing. Analysis will not work.[/red]")
        raise SystemExit(1)


def _print_tool_group(
    preflight: dict[str, dict[str, bool | str]],
    label: str,
    group: str,
    is_required: bool,
) -> bool:
    """Print tool availability for a group. Returns True if all tools available."""
    console.print(f"\n[bold]{label}:[/bold]")
    group_ok = True
    for name, info in preflight.items():
        if info["group"] != group:
            continue
        if info["available"]:
            console.print(f"  [green]\u2713[/green] {name}")
        elif is_required:
            console.print(f"  [red]\u2717[/red] {name} \u2014 install via {info['package']}")
            group_ok = False
        else:
            console.print(f"  [dim]\u2022[/dim] {name} \u2014 {info['package']}")
            group_ok = False
    return group_ok


def _preflight_check() -> dict[str, dict[str, bool | str]]:
    """Check availability of external tool dependencies.

    Returns:
        Dict mapping tool name to status info with group classification.
    """
    import shutil

    tools = {
        # Core (required for indexing)
        "ripgrep": {"cmd": "rg", "package": "ripgrep", "group": "core"},
        "gitnexus": {"cmd": "gitnexus", "package": "gitnexus (npm)", "group": "core"},
        "repomix": {"cmd": "repomix", "package": "repomix (npm)", "group": "core"},
        "npx": {"cmd": "npx", "package": "Node.js", "group": "core"},
        # Static analysis (optional, enrich indexer output)
        "semgrep": {"cmd": "semgrep", "package": "semgrep (pip or brew)", "group": "analysis"},
        "ruff": {"cmd": "ruff", "package": "ruff (pip or brew)", "group": "analysis"},
        "ty": {"cmd": "ty", "package": "ty (pip)", "group": "analysis"},
        "radon": {"cmd": "radon", "package": "radon (pip)", "group": "analysis"},
        "vulture": {"cmd": "vulture", "package": "vulture (pip)", "group": "analysis"},
        "pipdeptree": {"cmd": "pipdeptree", "package": "pipdeptree (pip)", "group": "analysis"},
        # Security scanners
        "betterleaks": {"cmd": "betterleaks", "package": "betterleaks (brew or mise)", "group": "security"},
        "bandit": {"cmd": "bandit", "package": "bandit (pip)", "group": "security"},
        "osv-scanner": {"cmd": "osv-scanner", "package": "osv-scanner (mise)", "group": "security"},
    }

    result: dict[str, dict[str, bool | str]] = {}
    for name, info in tools.items():
        available = shutil.which(info["cmd"]) is not None
        result[name] = {"available": available, "package": info["package"], "group": info["group"]}

    return result


if __name__ == "__main__":
    app()
