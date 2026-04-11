"""Bootstrap stage: generate CLAUDE.md with codeprobe instructions.

Produces a ``CLAUDE.md`` section bounded by ``<!-- codeprobe:start -->`` /
``<!-- codeprobe:end -->`` markers so it can be updated in place without
affecting other content in the file.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from jinja2 import Environment, FileSystemLoader
from loguru import logger

from codeprobe.bootstrap import BootstrapStage, StageResult

if TYPE_CHECKING:
    from codeprobe.detect import ProjectProfile
    from codeprobe.scanners.catalog import ScannerSpec

_TEMPLATES_DIR = Path(__file__).parent / "templates" / "claude-md"
_START_MARKER = "<!-- codeprobe:start -->"
_END_MARKER = "<!-- codeprobe:end -->"
_MARKER_PATTERN = re.compile(
    rf"{re.escape(_START_MARKER)}.*?{re.escape(_END_MARKER)}",
    re.DOTALL,
)


def render_claude_md_section(
    profile: ProjectProfile,
    specs: list[ScannerSpec],
    *,
    has_hooks: bool = True,
    has_ci: bool = True,
    has_gitnexus: bool = True,
    has_commitizen: bool = False,
    pre_commit_hooks: list[str] | None = None,
    pre_push_hooks: list[str] | None = None,
) -> str:
    """Render the codeprobe section for CLAUDE.md.

    Args:
        profile: Detected project profile.
        specs: Selected scanner specs.
        has_hooks: Whether lefthook.yml was generated.
        has_ci: Whether CI/CD workflows were generated.
        has_gitnexus: Whether GitNexus analysis was run.
        has_commitizen: Whether commitizen commit-msg hooks are active.
        pre_commit_hooks: Names of pre-commit hook jobs.
        pre_push_hooks: Names of pre-push hook jobs.

    Returns:
        Rendered markdown section with start/end markers.
    """
    env = Environment(  # noqa: S701 — templates produce markdown, not HTML
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        keep_trailing_newline=True,
    )
    template = env.get_template("claude-md.md.j2")

    return template.render(
        languages=profile.languages,
        frameworks=profile.frameworks,
        iac_types=profile.iac_types,
        scanner_names=[s.name for s in specs],
        has_hooks=has_hooks,
        has_ci=has_ci,
        has_gitnexus=has_gitnexus,
        has_commitizen=has_commitizen,
        pre_commit_hooks=pre_commit_hooks or [],
        pre_push_hooks=pre_push_hooks or [],
    )


def run_claude_md_stage(
    repo_path: Path,
    profile: ProjectProfile,
    specs: list[ScannerSpec],
) -> StageResult:
    """Generate or update CLAUDE.md with codeprobe instructions.

    Merge strategy:
    - If CLAUDE.md exists with codeprobe markers, replace only that section.
    - If CLAUDE.md exists without markers, append the section.
    - If CLAUDE.md doesn't exist, create it.

    Args:
        repo_path: Path to the repository root.
        profile: Detected project profile.
        specs: Selected scanner specs.

    Returns:
        StageResult indicating what happened.
    """
    # Detect context for the template
    has_hooks = (repo_path / "lefthook.yml").exists()
    has_ci = (repo_path / ".github" / "workflows" / "codeprobe-analysis.yml").exists() or (
        repo_path / ".codeprobe-ci.yml"
    ).exists()
    has_gitnexus = (repo_path / ".gitnexus").is_dir()
    has_commitizen = _detect_commitizen(repo_path)

    pre_commit_hooks = _collect_hook_names(specs, hook_type="pre_commit")
    pre_push_hooks = _collect_hook_names(specs, hook_type="pre_push")

    section = render_claude_md_section(
        profile,
        specs,
        has_hooks=has_hooks,
        has_ci=has_ci,
        has_gitnexus=has_gitnexus,
        has_commitizen=has_commitizen,
        pre_commit_hooks=pre_commit_hooks,
        pre_push_hooks=pre_push_hooks,
    )

    # Find the target file
    claude_md = _find_claude_md(repo_path)

    if claude_md.exists():
        existing = claude_md.read_text()
        if _START_MARKER in existing:
            # Replace existing section
            updated = _MARKER_PATTERN.sub(section.strip(), existing)
            claude_md.write_text(updated)
            logger.info("Updated codeprobe section in {}", claude_md)
            return StageResult(
                stage=BootstrapStage.CLAUDE_MD,
                status="merged",
                files=[str(claude_md)],
                message="Updated existing codeprobe section",
            )
        # Append to existing file
        claude_md.write_text(existing.rstrip() + "\n\n" + section)
        logger.info("Appended codeprobe section to {}", claude_md)
        return StageResult(
            stage=BootstrapStage.CLAUDE_MD,
            status="merged",
            files=[str(claude_md)],
            message="Appended codeprobe section",
        )

    # Create new file
    claude_md.write_text(section)
    logger.info("Created {}", claude_md)
    return StageResult(
        stage=BootstrapStage.CLAUDE_MD,
        status="created",
        files=[str(claude_md)],
        message="Created CLAUDE.md",
    )


def _find_claude_md(repo_path: Path) -> Path:
    """Find the best location for CLAUDE.md.

    Checks ``CLAUDE.md`` at repo root first, then ``.claude/CLAUDE.md``.
    Returns the first existing path, or ``CLAUDE.md`` at root as default.

    Args:
        repo_path: Repository root.

    Returns:
        Path to the CLAUDE.md file (may not exist yet).
    """
    candidates = [
        repo_path / "CLAUDE.md",
        repo_path / ".claude" / "CLAUDE.md",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _detect_commitizen(repo_path: Path) -> bool:
    """Check if the project uses commitizen.

    Args:
        repo_path: Repository root.

    Returns:
        True if pyproject.toml contains [tool.commitizen].
    """
    pyproject = repo_path / "pyproject.toml"
    if not pyproject.exists():
        return False
    return "[tool.commitizen]" in pyproject.read_text()


def _collect_hook_names(specs: list[ScannerSpec], *, hook_type: str) -> list[str]:
    """Collect scanner names that have hooks of the given type.

    Args:
        specs: Scanner specs to check.
        hook_type: Either "pre_commit" or "pre_push".

    Returns:
        List of scanner names that have the specified hook type.
    """
    attr = f"{hook_type}_cmd"
    return [s.name for s in specs if getattr(s, attr, None) is not None]
