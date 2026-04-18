"""Shared pytest fixtures for codeprobe tests."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@pytest.fixture
def git_repo_factory(tmp_path: Path) -> Callable[[list[dict[str, Any]]], Path]:
    """Create an isolated git repository populated with a scripted sequence of commits.

    The returned factory accepts a list of commit specs. Each spec is a dict
    supporting the following keys:

    - ``files`` (dict[str, str], optional): Mapping of repo-relative paths to
      file contents. The files are written (creating parent directories as
      needed) before the commit is created. For path removals, use
      ``"remove"``.
    - ``remove`` (list[str], optional): Repo-relative paths to ``git rm``
      before committing.
    - ``rename`` (tuple[str, str], optional): ``(old_path, new_path)`` pair
      applied via ``git mv`` before ``git add``.
    - ``message`` (str, required): Commit message.
    - ``author`` (str, optional): Override ``user.name`` for this commit.
    - ``author_email`` (str, optional): Override ``user.email`` for this commit.
    - ``date`` (str, optional): Value assigned to ``GIT_AUTHOR_DATE`` and
      ``GIT_COMMITTER_DATE`` (any format git accepts).

    The repo is initialized with ``main`` as the initial branch, local
    ``user.name`` / ``user.email`` / ``commit.gpgsign=false`` config, and is
    completely isolated under ``tmp_path``.

    Args:
        tmp_path: pytest-provided per-test temporary directory.

    Returns:
        Factory callable that takes a commit spec list and returns the repo root.
    """

    def _make(commits: list[dict[str, Any]]) -> Path:
        repo = tmp_path / "repo"
        repo.mkdir(exist_ok=True)

        subprocess.run(
            ["git", "init", "--initial-branch=main", "-q"],
            cwd=repo,
            check=True,
        )
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=repo,
            check=True,
        )
        subprocess.run(
            ["git", "config", "commit.gpgsign", "false"],
            cwd=repo,
            check=True,
        )

        for commit in commits:
            rename = commit.get("rename")
            if rename is not None:
                old, new = rename
                new_path = repo / new
                new_path.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    ["git", "mv", old, new],
                    cwd=repo,
                    check=True,
                )

            for fpath, content in commit.get("files", {}).items():
                p = repo / fpath
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content)

            for fpath in commit.get("remove", []):
                subprocess.run(["git", "rm", "-q", fpath], cwd=repo, check=True)

            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)

            env = None
            author = commit.get("author")
            author_email = commit.get("author_email")
            date = commit.get("date")
            if author is not None or author_email is not None or date is not None:
                import os

                env = os.environ.copy()
                if author is not None:
                    env["GIT_AUTHOR_NAME"] = author
                    env["GIT_COMMITTER_NAME"] = author
                if author_email is not None:
                    env["GIT_AUTHOR_EMAIL"] = author_email
                    env["GIT_COMMITTER_EMAIL"] = author_email
                if date is not None:
                    env["GIT_AUTHOR_DATE"] = date
                    env["GIT_COMMITTER_DATE"] = date

            subprocess.run(
                ["git", "commit", "-m", commit["message"], "--quiet", "--allow-empty"],
                cwd=repo,
                check=True,
                env=env,
            )

        return repo

    return _make
