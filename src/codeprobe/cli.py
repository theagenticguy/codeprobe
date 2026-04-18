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
from loguru import logger
from rich.console import Console

from codeprobe import __version__
from codeprobe.config import Settings, get_settings
from codeprobe.display import display_welcome

if TYPE_CHECKING:
    from codeprobe.models.output import VerdictResponse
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
        list[str] | None,
        Parameter(
            help="Scanner name (repeatable). Available: ruff, ty, semgrep, bandit, "
            "betterleaks, osv, vulture, radon, gitnexus, biome, tsc, npm_audit, "
            "checkov, tflint, hadolint, trivy, grype, pip_audit, clamav. "
            "Defaults to all.",
        ),
    ] = None,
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
        $ codeprobe scan . --scanners ruff --scanners ty --scanners semgrep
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

    scanner_list = scanners or None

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


@app.command
def detect(
    path: Annotated[
        Path,
        Parameter(help="Path to the repository to detect."),
    ] = Path(),
) -> None:
    """Detect project type and output a JSON ProjectProfile.

    Scans the repository for languages, frameworks, IaC types, manifest
    files, and source directories. Prints the result as JSON to stdout.

    Example:
        $ codeprobe detect .
        $ codeprobe detect /path/to/repo
    """
    import sys

    from codeprobe.detect import detect_and_print

    repo_path = path.resolve()
    if not repo_path.is_dir():
        print(f"Error: Not a directory: {repo_path}", file=sys.stderr)
        raise SystemExit(1)

    print(detect_and_print(repo_path))


@app.command
def init(
    path: Annotated[
        Path,
        Parameter(help="Path to the repository to initialize."),
    ] = Path(),
) -> None:
    """Initialize codeprobe for a repository by generating .codeprobe.toml.

    Runs project detection, selects recommended scanners, and writes a
    ``.codeprobe.toml`` config file. If the file already exists, it is
    not overwritten (use ``--force`` or delete it manually).

    Example:
        $ codeprobe init .
        $ codeprobe init /path/to/repo
    """
    import sys

    from codeprobe.bootstrap.config import generate_config_toml
    from codeprobe.detect import detect_project
    from codeprobe.scanners.catalog import select_scanners

    repo_path = path.resolve()
    if not repo_path.is_dir():
        print(f"Error: Not a directory: {repo_path}", file=sys.stderr)
        raise SystemExit(1)

    config_path = repo_path / ".codeprobe.toml"
    if config_path.exists():
        console.print(f"[yellow].codeprobe.toml already exists at {config_path}[/yellow]")
        console.print("Delete it first if you want to regenerate.")
        raise SystemExit(1)

    profile = detect_project(repo_path)
    specs = select_scanners(profile)
    scanner_names = [s.name for s in specs]

    config_path.write_text(generate_config_toml(profile, specs))

    # Print summary
    console.print()
    console.print("[bold]Codeprobe initialized[/bold]")
    console.print(f"  Config: [cyan]{config_path}[/cyan]")
    console.print(f"  Languages: [magenta]{', '.join(profile.languages) or 'none detected'}[/magenta]")
    console.print(f"  Frameworks: [magenta]{', '.join(profile.frameworks) or 'none detected'}[/magenta]")
    console.print(f"  IaC types: [magenta]{', '.join(profile.iac_types) or 'none detected'}[/magenta]")
    console.print(f"  Scanners: [green]{', '.join(scanner_names)}[/green]")
    if profile.src_dirs:
        console.print(f"  Source dirs: [cyan]{', '.join(profile.src_dirs)}[/cyan]")
    console.print()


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


@app.command
def bootstrap(
    path: Annotated[
        Path,
        Parameter(help="Path to the repository to bootstrap."),
    ] = Path(),
    *,
    only: Annotated[
        str,
        Parameter(help="Comma-separated stages to run (config,hooks,ci,plugin,gitnexus,claude-md)."),
    ] = "",
    skip: Annotated[
        str,
        Parameter(help="Comma-separated stages to skip."),
    ] = "",
    force: Annotated[
        bool,
        Parameter(help="Overwrite existing files instead of skipping."),
    ] = False,
    ci_provider: Annotated[
        Literal["github", "gitlab", "both"],
        Parameter(help="CI/CD provider for workflow generation."),
    ] = "both",
) -> None:
    """Set up the complete codeprobe developer experience.

    Runs up to six stages: config (.codeprobe.toml), hooks (lefthook.yml),
    ci (CI/CD workflows), plugin (Claude Code plugin + review hooks),
    gitnexus (code intelligence graph), and claude-md (CLAUDE.md generation).

    Example:
        $ codeprobe bootstrap .
        $ codeprobe bootstrap . --only hooks,plugin
        $ codeprobe bootstrap . --skip gitnexus --force
    """
    import sys

    from codeprobe.bootstrap import BootstrapStage, run_bootstrap

    repo_path = path.resolve()
    if not repo_path.is_dir():
        print(f"Error: Not a directory: {repo_path}", file=sys.stderr)
        raise SystemExit(1)

    only_stages = [BootstrapStage(s.strip()) for s in only.split(",") if s.strip()] or None
    skip_stages = [BootstrapStage(s.strip()) for s in skip.split(",") if s.strip()]

    console.print()
    console.print("[bold]Codeprobe Bootstrap[/bold]")
    console.print(f"  Repository: [cyan]{repo_path}[/cyan]")
    if only_stages:
        console.print(f"  Stages: [magenta]{', '.join(s.value for s in only_stages)}[/magenta]")
    if skip_stages:
        console.print(f"  Skip: [yellow]{', '.join(s.value for s in skip_stages)}[/yellow]")

    results = run_bootstrap(
        repo_path,
        only=only_stages,
        skip=skip_stages,
        force=force,
        ci_provider=ci_provider,
    )

    # Summary
    created = sum(1 for r in results if r.status == "created")
    merged = sum(1 for r in results if r.status == "merged")
    skipped = sum(1 for r in results if r.status == "skipped")
    failed = sum(1 for r in results if r.status == "failed")

    console.print()
    console.print("[bold]Bootstrap Summary[/bold]")
    if created:
        console.print(f"  [green]{created} stage(s) created[/green]")
    if merged:
        console.print(f"  [blue]{merged} stage(s) merged[/blue]")
    if skipped:
        console.print(f"  [yellow]{skipped} stage(s) skipped[/yellow]")
    if failed:
        console.print(f"  [red]{failed} stage(s) failed[/red]")
        raise SystemExit(1)


@app.command
def verdict(
    path: Annotated[Path, Parameter(help="Path to the repository.")] = Path(),
    *,
    base: Annotated[str, Parameter(help="Git base ref (default: main).")] = "main",
    head: Annotated[str, Parameter(help="Git head ref (default: HEAD).")] = "HEAD",
    output_format: Annotated[
        Literal["json", "summary", "markdown"],
        Parameter(name="--output-format", help="Output format: json, summary, or markdown."),
    ] = "summary",
    exit_code: Annotated[
        bool,
        Parameter(help="Exit with the tier-mapped exit code (0/1/2/3) instead of 0."),
    ] = False,
    snapshot: Annotated[
        bool,
        Parameter(help="Persist a risk snapshot to .codeprobe/history/ after computing the verdict."),
    ] = True,
) -> None:
    """Compute a change verdict for the diff between base and head.

    Produces a 5-tier verdict (auto_merge, single_review, dual_review,
    expert_review, block) driven by the deterministic verdict engine. The
    command wraps :func:`codeprobe.verdict.compute_verdict` and optionally
    persists a risk snapshot via :func:`codeprobe.temporal.persist_risk_snapshot`
    as a post-hook.

    Example:
        $ codeprobe verdict .
        $ codeprobe verdict . --base origin/main --output-format json
        $ codeprobe verdict . --exit-code

    With ``--exit-code``, the process exits with:

      - 0 = auto_merge
      - 1 = single_review or dual_review
      - 2 = expert_review
      - 3 = block
    """
    import sys

    from codeprobe.temporal import persist_risk_snapshot
    from codeprobe.verdict import _TIER_EXIT_CODES, compute_verdict

    repo_path = path.resolve()
    if not repo_path.is_dir():
        print(f"Error: Not a directory: {repo_path}", file=sys.stderr)
        raise SystemExit(1)

    response = compute_verdict(repo_path, base_ref=base, head_ref=head)

    # Post-hook: persist risk snapshot (best-effort — must not block verdict output)
    if snapshot:
        try:
            persist_risk_snapshot(repo_path)
        except Exception:  # noqa: BLE001 — snapshot failure should not block verdict
            logger.warning("Failed to persist risk snapshot; continuing with verdict output")

    # Render
    if output_format == "json":
        sys.stdout.write(response.model_dump_json(indent=2, by_alias=True, exclude_none=True))
        sys.stdout.write("\n")
    elif output_format == "markdown":
        sys.stdout.write(response.review_comment_markdown or "")
        sys.stdout.write("\n")
    else:
        _render_verdict_summary(response)

    # Exit with tier-mapped code if requested
    if exit_code:
        tier = response.verdict.verdict
        code = _TIER_EXIT_CODES.get(tier, 0)
        raise SystemExit(code)


_VERDICT_TIER_STYLES = {
    "auto_merge": ("green", "AUTO-MERGE"),
    "single_review": ("yellow", "SINGLE REVIEW"),
    "dual_review": ("yellow", "DUAL REVIEW"),
    "expert_review": ("dark_orange", "EXPERT REVIEW"),
    "block": ("red", "BLOCK"),
}


def _render_verdict_summary(response: VerdictResponse) -> None:
    """Render a concise human-readable verdict summary to the console.

    Keeps output under ~40 lines to fit in a typical terminal viewport.
    """
    verdict = response.verdict
    tier = verdict.verdict
    color, label = _VERDICT_TIER_STYLES.get(tier, ("white", tier.upper()))

    console.print()
    console.print(f"[bold {color}]Verdict: {label}[/bold {color}]")
    console.print(
        f"  Confidence: [bold]{verdict.confidence:.0%}[/bold]  "
        f"Exit code: [bold]{response.exit_code}[/bold]  "
        f"Freshness: [bold]{response.index_freshness.freshness}[/bold]",
    )
    console.print(
        f"  Files changed: [cyan]{len(verdict.files_changed)}[/cyan]  "
        f"Blast radius: [cyan]{verdict.blast_radius}[/cyan]  "
        f"Communities: [cyan]{len(verdict.affected_communities)}[/cyan]",
    )

    # Top 5 signals
    if verdict.signals:
        console.print()
        console.print("[bold]Top signals:[/bold]")
        for sig in verdict.signals[:5]:
            sev_color = {
                "info": "dim",
                "warning": "yellow",
                "escalation": "dark_orange",
                "block": "red",
            }.get(sig.severity, "white")
            console.print(
                f"  [{sev_color}]\u2022[/{sev_color}] "
                f"[bold]{sig.signal_type}[/bold] ({sig.severity}): {sig.description}",
            )

    # Recommended reviewers
    if verdict.recommended_reviewers:
        console.print()
        console.print("[bold]Recommended reviewers:[/bold]")
        for rev in verdict.recommended_reviewers[:5]:
            console.print(f"  - {rev.identity} ([dim]{rev.reason}[/dim])")

    # Brief rationale — final line of reasoning chain
    if verdict.reasoning_chain:
        console.print()
        console.print("[bold]Rationale:[/bold]")
        console.print(f"  [dim]{verdict.reasoning_chain[-1]}[/dim]")

    # Block reason
    if response.should_block:
        console.print()
        console.print("[bold red]This change is BLOCKED.[/bold red]")
        if verdict.escalation_reasons:
            console.print(f"  [red]{verdict.escalation_reasons[0]}[/red]")

    console.print()


# ---------------------------------------------------------------------------
# MCP server subcommand (``codeprobe mcp serve``)
# ---------------------------------------------------------------------------

mcp_app = App(name="mcp", help="MCP server commands.")


@mcp_app.command
def serve(
    *,
    http: Annotated[
        int | None,
        Parameter(help="HTTP port to serve on. Omit for stdio transport."),
    ] = None,
) -> None:
    """Run the codeprobe MCP server.

    Defaults to stdio transport (for Claude Code, Claude Desktop, and other
    MCP clients that launch the server as a subprocess). Pass ``--http PORT``
    to expose the server over HTTP on ``127.0.0.1``.

    Example:
        $ codeprobe mcp serve
        $ codeprobe mcp serve --http 4748
    """
    from codeprobe.mcp.server import mcp as mcp_server

    if http is not None:
        mcp_server.run(transport="http", host="127.0.0.1", port=http)
    else:
        mcp_server.run()  # stdio default


app.command(mcp_app)


if __name__ == "__main__":
    app()
