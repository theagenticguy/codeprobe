"""Bootstrap stage: install Claude Code skills, agents, hooks, and settings.

Copies the bundled codeprobe skills and agents directly into the target
repository's ``.claude/skills/`` and ``.claude/agents/`` directories and
installs the review-before-commit hook with appropriate ``settings.json``
entries.
"""

from __future__ import annotations

import json
import shutil
import stat
from pathlib import Path

from loguru import logger

from codeprobe.bootstrap import BootstrapStage, StageResult

# Template root lives next to this file
_TEMPLATES_DIR = Path(__file__).parent / "templates"

# Hook identity keys used to detect duplicates when merging settings.json
_HOOK_COMMAND = "bash .claude/hooks/review-before-commit.sh"
_POST_TOOL_USE_GITNEXUS_COMMAND = "bash .claude/hooks/post-tool-use-gitnexus.sh"

_DEFAULT_HOOK_SETTINGS: dict = {
    "hooks": {
        "PreToolUse": [
            {
                "matcher": "Bash",
                "hooks": [
                    {
                        "type": "command",
                        "command": _HOOK_COMMAND,
                    }
                ],
            }
        ],
        "PostToolUse": [
            {
                "matcher": "Bash",
                "hooks": [
                    {
                        "type": "command",
                        "command": _POST_TOOL_USE_GITNEXUS_COMMAND,
                    }
                ],
            }
        ],
    }
}


def run_plugin_stage(repo_path: Path, *, force: bool = False) -> StageResult:  # noqa: ARG001
    """Install codeprobe skills, agents, and review hook into a target repository.

    Skills and agents are merged into ``.claude/skills/`` and
    ``.claude/agents/`` respectively — individual files are overwritten to
    ensure the latest versions, but existing non-codeprobe entries in those
    directories are preserved.  ``settings.json`` is always merged so that
    existing user configuration is preserved.

    Args:
        repo_path: Path to the target repository root.
        force: Unused for this stage (files always overwrite, settings
            always merges).  Accepted for API consistency with other stages.

    Returns:
        StageResult with a list of all written file paths.
    """
    written_files: list[str] = []

    plugin_src = _TEMPLATES_DIR / "claude-plugin"

    if not plugin_src.is_dir():
        return StageResult(
            stage=BootstrapStage.PLUGIN,
            status="failed",
            message=f"Plugin template directory not found: {plugin_src}",
        )

    # --- 1. Merge skills and agents into .claude/ ---
    claude_dir = repo_path / ".claude"

    for folder in ("skills", "agents"):
        src_dir = plugin_src / folder
        if not src_dir.is_dir():
            continue
        dst_dir = claude_dir / folder
        dst_dir.mkdir(parents=True, exist_ok=True)

        for item in src_dir.iterdir():
            dst_item = dst_dir / item.name
            if item.is_dir():
                if dst_item.exists():
                    shutil.rmtree(dst_item)
                shutil.copytree(item, dst_item)
                written_files.extend(str(p) for p in sorted(dst_item.rglob("*")) if p.is_file())
            else:
                shutil.copy2(item, dst_item)
                written_files.append(str(dst_item))

    # --- 2. Copy hooks and make executable ---
    hooks_to_install: list[tuple[Path, Path]] = [
        (
            _TEMPLATES_DIR / "hooks" / "review-before-commit.sh",
            repo_path / ".claude" / "hooks" / "review-before-commit.sh",
        ),
        (
            plugin_src / "hooks" / "post-tool-use-gitnexus.sh",
            repo_path / ".claude" / "hooks" / "post-tool-use-gitnexus.sh",
        ),
    ]

    for hook_src, hook_dst in hooks_to_install:
        if not hook_src.is_file():
            return StageResult(
                stage=BootstrapStage.PLUGIN,
                status="failed",
                message=f"Hook template not found: {hook_src}",
            )

        hook_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(hook_src, hook_dst)
        hook_dst.chmod(
            hook_dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH,
        )
        written_files.append(str(hook_dst))
        logger.debug("Installed hook: {}", hook_dst)

    # --- 3. Create or merge .claude/settings.json ---
    settings_path = repo_path / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)

    if settings_path.exists():
        existing = _read_json(settings_path)
        merged = _merge_hook_settings(existing, _DEFAULT_HOOK_SETTINGS)
        _write_json(settings_path, merged)
        status = "merged"
        logger.debug("Merged hook config into existing settings.json")
    else:
        _write_json(settings_path, _DEFAULT_HOOK_SETTINGS)
        status = "created"
        logger.debug("Created settings.json with hook config")

    written_files.append(str(settings_path))

    return StageResult(
        stage=BootstrapStage.PLUGIN,
        status=status,
        files=written_files,
        message=f"Installed skills, agents ({len(written_files)} files), hook, and settings",
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read_json(path: Path) -> dict:
    """Read a JSON file, returning an empty dict on parse failure."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        logger.warning("Could not parse {}, treating as empty", path)
        return {}


def _write_json(path: Path, data: dict) -> None:
    """Write a dict as pretty-printed JSON."""
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _merge_hook_settings(existing: dict, new: dict) -> dict:
    """Merge hook entries into existing settings without removing other keys.

    Strategy:
    - Top-level keys from *existing* are preserved.
    - ``hooks`` dict is merged per hook-event (e.g. ``PreToolUse``).
    - Within a hook-event list, entries with the same ``matcher`` are
      deduplicated by the ``command`` string of their inner hooks.
    """
    merged = dict(existing)

    new_hooks = new.get("hooks", {})
    existing_hooks = merged.get("hooks", {})

    for event_name, new_entries in new_hooks.items():
        if event_name not in existing_hooks:
            existing_hooks[event_name] = new_entries
            continue

        # Merge entry-by-entry, keyed on matcher
        existing_entries = existing_hooks[event_name]
        existing_matchers: dict[str, dict] = {e.get("matcher", ""): e for e in existing_entries}

        for new_entry in new_entries:
            matcher = new_entry.get("matcher", "")
            if matcher not in existing_matchers:
                existing_entries.append(new_entry)
                continue

            # Matcher exists — merge inner hooks by command string
            existing_inner = existing_matchers[matcher].get("hooks", [])
            existing_cmds = {h.get("command", "") for h in existing_inner}
            for hook in new_entry.get("hooks", []):
                if hook.get("command", "") not in existing_cmds:
                    existing_inner.append(hook)

        existing_hooks[event_name] = existing_entries

    merged["hooks"] = existing_hooks
    return merged
