"""One-command developer experience bootstrap for codeprobe.

Orchestrates six stages to set up the complete codeprobe + GitNexus + Claude Code
experience in a target repository:

1. **config** — Generate ``.codeprobe.toml`` from auto-detection
2. **hooks** — Generate ``lefthook.yml`` with scanner-appropriate git hooks
3. **ci** — Generate CI/CD workflow templates (GitHub Actions / GitLab CI)
4. **plugin** — Install Claude Code plugin (skills, commands, agents, review hooks)
5. **gitnexus** — Run GitNexus analysis for code intelligence graph
6. **claude-md** — Generate ``CLAUDE.md`` with project-specific instructions
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Literal

from loguru import logger
from rich.console import Console

from codeprobe.detect import detect_project
from codeprobe.scanners.catalog import select_scanners

if TYPE_CHECKING:
    from pathlib import Path

    from codeprobe.detect import ProjectProfile
    from codeprobe.scanners.catalog import ScannerSpec

console = Console()


class BootstrapStage(StrEnum):
    """Stages of the bootstrap pipeline."""

    CONFIG = "config"
    HOOKS = "hooks"
    CI = "ci"
    PLUGIN = "plugin"
    GITNEXUS = "gitnexus"
    CLAUDE_MD = "claude-md"


@dataclass
class StageResult:
    """Result of a single bootstrap stage."""

    stage: BootstrapStage
    status: Literal["created", "skipped", "merged", "failed"]
    files: list[str] = field(default_factory=list)
    message: str = ""


def run_bootstrap(
    repo_path: Path,
    *,
    only: list[BootstrapStage] | None = None,
    skip: list[BootstrapStage] | None = None,
    force: bool = False,
    ci_provider: Literal["github", "gitlab", "both"] = "both",
) -> list[StageResult]:
    """Run all bootstrap stages in dependency order.

    Args:
        repo_path: Path to the target repository.
        only: If provided, run only these stages.
        skip: Stages to skip.
        force: Overwrite existing files instead of skipping.
        ci_provider: CI/CD provider to generate templates for.

    Returns:
        List of StageResult for each executed stage.
    """
    skip_set = set(skip) if skip else set()
    only_set = set(only) if only else None

    # Detect project type (shared across all stages)
    profile = detect_project(repo_path)
    specs = select_scanners(profile)
    logger.info("Detected: languages={}, frameworks={}, scanners={}", profile.languages, profile.frameworks, len(specs))

    results: list[StageResult] = []

    # Stage execution order (dependency-driven)
    stages: list[tuple[BootstrapStage, str]] = [
        (BootstrapStage.CONFIG, "Scanner configuration"),
        (BootstrapStage.HOOKS, "Git hooks"),
        (BootstrapStage.CI, "CI/CD workflows"),
        (BootstrapStage.PLUGIN, "Claude Code plugin"),
        (BootstrapStage.GITNEXUS, "GitNexus analysis"),
        (BootstrapStage.CLAUDE_MD, "CLAUDE.md generation"),
    ]

    for stage, label in stages:
        if only_set and stage not in only_set:
            continue
        if stage in skip_set:
            results.append(StageResult(stage=stage, status="skipped", message="Skipped by user"))
            continue

        console.print(f"\n[bold cyan]Stage: {label}[/bold cyan]")
        result = _run_stage(stage, repo_path, profile, specs, force=force, ci_provider=ci_provider)
        results.append(result)

        if result.status == "failed":
            console.print(f"  [red]Failed:[/red] {result.message}")
        elif result.status == "skipped":
            console.print(f"  [yellow]Skipped:[/yellow] {result.message}")
        else:
            for f in result.files:
                console.print(f"  [green]{'Wrote' if result.status == 'created' else 'Merged'}:[/green] {f}")

    return results


def _run_stage(  # noqa: PLR0911
    stage: BootstrapStage,
    repo_path: Path,
    profile: ProjectProfile,
    specs: list[ScannerSpec],
    *,
    force: bool,
    ci_provider: str,
) -> StageResult:
    """Dispatch to the appropriate stage handler."""
    try:
        if stage == BootstrapStage.CONFIG:
            from codeprobe.bootstrap.config import run_config_stage

            return run_config_stage(repo_path, profile, specs, force=force)

        if stage == BootstrapStage.HOOKS:
            from codeprobe.bootstrap.hooks import run_hooks_stage

            return run_hooks_stage(repo_path, profile, specs, force=force)

        if stage == BootstrapStage.CI:
            from codeprobe.bootstrap.ci import run_ci_stage

            return run_ci_stage(repo_path, ci_provider=ci_provider, force=force)

        if stage == BootstrapStage.PLUGIN:
            from codeprobe.bootstrap.plugin import run_plugin_stage

            return run_plugin_stage(repo_path, force=force)

        if stage == BootstrapStage.GITNEXUS:
            from codeprobe.bootstrap.gitnexus import run_gitnexus_stage

            return run_gitnexus_stage(repo_path)

        if stage == BootstrapStage.CLAUDE_MD:
            from codeprobe.bootstrap.claude_md import run_claude_md_stage

            return run_claude_md_stage(repo_path, profile, specs)

    except Exception as exc:  # noqa: BLE001
        logger.exception("Stage {} failed", stage.value)
        return StageResult(stage=stage, status="failed", message=str(exc))

    return StageResult(stage=stage, status="failed", message=f"Unknown stage: {stage}")  # pragma: no cover
