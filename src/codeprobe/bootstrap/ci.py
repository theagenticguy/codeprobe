"""Bootstrap stage: generate CI/CD workflow templates.

Delegates to the existing CI template renderers in ``codeprobe.ci`` and writes
the rendered templates to the appropriate locations for GitHub Actions and/or
GitLab CI.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from loguru import logger

from codeprobe.bootstrap import BootstrapStage, StageResult
from codeprobe.ci import render_github_actions, render_gitlab_ci

if TYPE_CHECKING:
    from pathlib import Path


def run_ci_stage(
    repo_path: Path,
    *,
    ci_provider: str = "both",
    force: bool = False,
) -> StageResult:
    """Generate CI/CD workflow templates for the target repository.

    Args:
        repo_path: Path to the repository root.
        ci_provider: Which CI provider to generate for — ``"github"``, ``"gitlab"``, or ``"both"``.
        force: Overwrite existing workflow files.

    Returns:
        StageResult indicating what happened.
    """
    providers = _resolve_providers(ci_provider)
    created_files: list[str] = []
    skipped_files: list[str] = []

    for provider in providers:
        target_path = _target_path(repo_path, provider)
        if target_path.exists() and not force:
            logger.debug("CI template already exists, skipping: {}", target_path)
            skipped_files.append(str(target_path))
            continue

        content = _render(provider)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(content)
        logger.info("Wrote CI template: {}", target_path)
        created_files.append(str(target_path))

    if not created_files and skipped_files:
        return StageResult(
            stage=BootstrapStage.CI,
            status="skipped",
            files=skipped_files,
            message="All CI templates already exist (use --force to overwrite)",
        )

    return StageResult(
        stage=BootstrapStage.CI,
        status="created",
        files=created_files,
        message=f"Generated {len(created_files)} CI workflow(s)",
    )


def _resolve_providers(ci_provider: str) -> list[str]:
    """Normalise the ci_provider argument into a list of provider keys."""
    if ci_provider == "both":
        return ["github", "gitlab"]
    return [ci_provider]


def _target_path(repo_path: Path, provider: str) -> Path:
    """Return the filesystem path where the CI template should be written."""
    if provider == "github":
        return repo_path / ".github" / "workflows" / "codeprobe-analysis.yml"
    return repo_path / ".codeprobe-ci.yml"


def _render(provider: str) -> str:
    """Render the CI template content for the given provider."""
    if provider == "github":
        return render_github_actions()
    return render_gitlab_ci()
