"""Bootstrap stage: generate lefthook.yml with scanner-appropriate git hooks.

Reads hook metadata from :class:`~codeprobe.scanners.catalog.ScannerSpec` and
composes a ``lefthook.yml`` using a Jinja2 template. Special handling for ruff
(two pre-commit jobs: check + format) and commitizen (commit-msg hook).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from jinja2 import Environment, FileSystemLoader
from loguru import logger

from codeprobe.bootstrap import BootstrapStage, StageResult

if TYPE_CHECKING:
    from codeprobe.detect import ProjectProfile
    from codeprobe.scanners.catalog import ScannerSpec

_TEMPLATES_DIR = Path(__file__).parent / "templates" / "lefthook"

# Lockfile names in priority order, mapped to the package manager.
_LOCKFILE_NAMES = (
    "uv.lock",
    "poetry.lock",
    "Pipfile.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "Gemfile.lock",
    "go.sum",
    "Cargo.lock",
)


@dataclass(frozen=True)
class _HookJob:
    """Single job entry for a lefthook hook section."""

    name: str
    run: str
    glob: str | None = None
    stage_fixed: bool = False


@dataclass
class HookComposer:
    """Composes lefthook.yml content from a project profile and scanner specs.

    Args:
        profile: Detected project profile.
        specs: Selected scanner specs for this project.
        repo_path: Path to the target repository (used for lockfile/commitizen detection).
    """

    profile: ProjectProfile
    specs: list[ScannerSpec]
    repo_path: Path = field(default_factory=Path)

    def compose(self) -> str:
        """Build the lefthook.yml content as a rendered string.

        Returns:
            The rendered lefthook.yml content.
        """
        src_dir = self._resolve_src_dir()
        lockfile = self._detect_lockfile()

        commit_msg_jobs = self._build_commit_msg_jobs()
        pre_commit_jobs = self._build_pre_commit_jobs(src_dir)
        pre_push_jobs = self._build_pre_push_jobs(src_dir, lockfile)

        env = Environment(  # noqa: S701 — YAML template, not web HTML
            loader=FileSystemLoader(str(_TEMPLATES_DIR)),
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        template = env.get_template("lefthook.yml.j2")

        return template.render(
            commit_msg_jobs=commit_msg_jobs,
            pre_commit_jobs=pre_commit_jobs,
            pre_push_jobs=pre_push_jobs,
        )

    def _resolve_src_dir(self) -> str:
        """Resolve the primary source directory from the project profile.

        Returns:
            The first source directory from the profile, or ``"src/"`` as default.
        """
        if self.profile.src_dirs:
            first_dir = next(iter(self.profile.src_dirs))
            # Ensure trailing slash for consistency
            return first_dir if first_dir.endswith("/") else f"{first_dir}/"
        return "src/"

    def _detect_lockfile(self) -> str:
        """Detect the lockfile in the repository.

        Returns:
            The name of the first detected lockfile, or ``"uv.lock"`` as default.
        """
        for name in _LOCKFILE_NAMES:
            if (self.repo_path / name).exists():
                logger.debug("Detected lockfile: {}", name)
                return name
        # Check manifest_files from profile as fallback
        for manifest in self.profile.manifest_files:
            base = Path(manifest).name
            if base in _LOCKFILE_NAMES:
                return base
        return "uv.lock"

    def _has_commitizen(self) -> bool:
        """Check if the repo uses commitizen by inspecting pyproject.toml."""
        pyproject = self.repo_path / "pyproject.toml"
        if not pyproject.exists():
            return False
        try:
            content = pyproject.read_text()
        except OSError:
            return False
        else:
            return "[tool.commitizen]" in content

    def _build_commit_msg_jobs(self) -> list[_HookJob]:
        """Build commit-msg hook jobs (commitizen if detected)."""
        jobs: list[_HookJob] = []
        if self._has_commitizen():
            jobs.append(_HookJob(name="conventional-commit", run="uv run cz check --commit-msg-file {1}"))
        return jobs

    def _build_pre_commit_jobs(self, src_dir: str) -> list[_HookJob]:
        """Build pre-commit hook jobs from scanner specs.

        Special handling for ruff: generates two jobs (ruff-check and ruff-format).
        """
        jobs: list[_HookJob] = []
        for spec in self.specs:
            if spec.pre_commit_cmd is None:
                continue

            cmd = spec.pre_commit_cmd.replace("{src_dir}", src_dir)

            if spec.name == "ruff":
                # Ruff gets two pre-commit jobs: check + format
                jobs.append(
                    _HookJob(
                        name="ruff-check",
                        run=cmd,
                        glob=spec.pre_commit_glob,
                        stage_fixed=spec.pre_commit_stage_fixed,
                    )
                )
                jobs.append(
                    _HookJob(
                        name="ruff-format",
                        run="uvx ruff format {staged_files}",
                        glob=spec.pre_commit_glob,
                        stage_fixed=spec.pre_commit_stage_fixed,
                    )
                )
            else:
                jobs.append(
                    _HookJob(
                        name=spec.name,
                        run=cmd,
                        glob=spec.pre_commit_glob,
                        stage_fixed=spec.pre_commit_stage_fixed,
                    )
                )
        return jobs

    def _build_pre_push_jobs(self, src_dir: str, lockfile: str) -> list[_HookJob]:
        """Build pre-push hook jobs from scanner specs.

        Special handling for ruff: generates two jobs (lint and format-check).
        """
        jobs: list[_HookJob] = []
        for spec in self.specs:
            if spec.pre_push_cmd is None:
                continue

            cmd = spec.pre_push_cmd.replace("{src_dir}", src_dir).replace("{lockfile}", lockfile)

            if spec.name == "ruff":
                # Ruff gets two pre-push jobs: lint + format-check
                jobs.append(_HookJob(name="lint", run=cmd))
                jobs.append(_HookJob(name="format-check", run=f"uvx ruff format --check {src_dir}"))
            elif spec.name == "ty":
                jobs.append(_HookJob(name="typecheck", run=cmd))
            else:
                jobs.append(_HookJob(name=spec.name, run=cmd))
        return jobs


def run_hooks_stage(
    repo_path: Path,
    profile: ProjectProfile,
    specs: list[ScannerSpec],
    *,
    force: bool = False,
) -> StageResult:
    """Generate lefthook.yml for the target repository.

    Args:
        repo_path: Path to the repository root.
        profile: Detected project profile.
        specs: Selected scanner specs.
        force: Overwrite existing lefthook.yml.

    Returns:
        StageResult indicating what happened.
    """
    hooks_path = repo_path / "lefthook.yml"

    if hooks_path.exists() and not force:
        return StageResult(
            stage=BootstrapStage.HOOKS,
            status="skipped",
            message=f"{hooks_path} already exists (use --force to overwrite)",
        )

    composer = HookComposer(profile=profile, specs=specs, repo_path=repo_path)
    content = composer.compose()

    hooks_path.write_text(content)
    hook_count = len([s for s in specs if s.pre_commit_cmd or s.pre_push_cmd])
    logger.info("Generated lefthook.yml with hooks for {} scanners", hook_count)

    return StageResult(
        stage=BootstrapStage.HOOKS,
        status="created",
        files=[str(hooks_path)],
        message="Generated lefthook.yml",
    )
