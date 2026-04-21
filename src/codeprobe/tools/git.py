"""Git history tools for codebase context analysis.

This module provides tools for extracting contextual information from git history:
- Files changed together (coupling detection)
- Commit history and messages
- Diffs for understanding code evolution
- Blame information for authorship context
- Temporal signals (commit types, decay-weighted churn, bus factor, etc.)

These tools help understand:
- Which files are coupled (change together frequently)
- How code has evolved over time
- Who has worked on what areas
- The intent behind changes (via commit messages)
- How risk concentrates in files over time
"""

from __future__ import annotations

import datetime
import math
import os
import re
import subprocess
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np
from loguru import logger

from .shell import ToolResult, run_command
from .validation import ValidationError, validate_repo_path


def git_files_changed_together(
    repo_path: str,
    file_path: str,
    limit: int = 100,
) -> str:
    """Find files that frequently change together with a given file (coupling detection).

    USE THIS TOOL:
    - To identify tightly coupled files that may need to change together
    - To understand implicit dependencies not captured by imports
    - To find related files when making changes
    - To detect architectural coupling patterns

    DO NOT USE:
    - For untracked files (not yet in git)
    - For files with no commit history

    Analyzes git history to find files that appear in the same commits
    as the target file, ranked by co-occurrence frequency.

    Args:
        repo_path: Absolute path to the repository root.
        file_path: Path to the file (relative to repo root or absolute).
        limit: Maximum number of commits to analyze (default 100).

    Returns:
        JSON with:
        - cochanged_files: List of {path, count, percentage} sorted by frequency
        - total_commits: Number of commits analyzed
        - file_path: The analyzed file

    Output Size: ~100 bytes per co-changed file.

    Example success:
        {"status": "success", "file_path": "src/auth.py", "total_commits": 45,
         "cochanged_files": [{"path": "src/user.py", "count": 20, "percentage": 44.4}, ...]}

    Example patterns detected:
        - High coupling (>50%): Files should possibly be merged or abstracted
        - Medium coupling (20-50%): Normal feature-level coupling
        - Low coupling (<20%): Incidental changes, less significant
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    # Normalize file path to be relative to repo
    if Path(file_path).is_absolute():
        try:
            file_path = str(Path(file_path).relative_to(repo))
        except ValueError:
            return ToolResult.error(f"File path {file_path} is not within repo {repo}").to_json()

    # Two subprocesses regardless of history length, because
    # `git log --name-only -- <pathspec>` filters the displayed filenames
    # down to the pathspec (hiding co-changed files). Strategy: Step 1
    # collects the hashes that touched the file; Step 2 batches them into
    # a single `git show` to emit every commit's full file set separated
    # by NUL markers. Layout of Step 2 output:
    #   \x00<hash>\n<file1>\n<file2>\n...\x00<hash>\n<file1>\n...
    commits_cmd = [
        "git",
        "log",
        f"-n{limit}",
        "--pretty=format:%H",
        "--",
        file_path,
    ]
    commits_result = run_command(commits_cmd, cwd=str(repo))

    if commits_result["status"] != "success":
        return ToolResult.error(
            f"Failed to get commits: {commits_result['stderr']}",
        ).to_json()

    commit_hashes = [h.strip() for h in commits_result["stdout"].strip().split("\n") if h.strip()]

    if not commit_hashes:
        return ToolResult.success(
            file_path=file_path,
            total_commits=0,
            cochanged_files=[],
            note="No commits found for this file",
        ).to_json()

    total_commits = len(commit_hashes)

    show_cmd = [
        "git",
        "show",
        "--name-only",
        "--pretty=format:%x00%H",
        *commit_hashes,
    ]
    show_result = run_command(show_cmd, cwd=str(repo), timeout=60)

    if show_result["status"] != "success":
        return ToolResult.error(
            f"Failed to read commit contents: {show_result['stderr']}",
        ).to_json()

    cochange_counter: Counter[str] = Counter()
    for chunk in show_result["stdout"].split("\x00"):
        lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        # First line is the commit hash; remaining lines are changed files.
        changed_files = lines[1:]
        other_files = [f for f in changed_files if f != file_path]
        cochange_counter.update(other_files)

    # Build ranked list
    cochanged_files = [
        {
            "path": path,
            "count": count,
            "percentage": round(100 * count / total_commits, 1),
        }
        for path, count in cochange_counter.most_common(50)
    ]

    logger.info(f"Found {len(cochanged_files)} co-changed files for {file_path}")

    return ToolResult.success(
        file_path=file_path,
        total_commits=total_commits,
        cochanged_files=cochanged_files,
    ).to_json()


def git_file_history(
    repo_path: str,
    file_path: str,
    limit: int = 20,
) -> str:
    """Get commit history for a specific file.

    USE THIS TOOL:
    - To understand how a file has evolved over time
    - To find when specific changes were introduced
    - To identify who has worked on a file
    - To trace the intent behind changes via commit messages

    DO NOT USE:
    - For repository-wide history (use git_recent_commits instead)
    - For files not yet tracked by git

    Returns recent commits that touched the specified file, including
    commit messages which often explain the "why" behind changes.

    Uses ``git log --follow`` so commits that touched the file under a
    previous name (before a ``git mv`` rename) are included. Note that
    ``--follow`` is a single-file operation: it only applies when exactly
    one pathspec is provided (which this function always does).

    Args:
        repo_path: Absolute path to the repository root.
        file_path: Path to the file (relative to repo root or absolute).
        limit: Maximum commits to return (default 20).

    Returns:
        JSON with commits array containing hash, author, date, and message.

    Output Size: ~200 bytes per commit.

    Example success:
        {"status": "success", "file_path": "src/main.py",
         "commits": [{"hash": "abc123", "author": "dev@example.com",
                      "date": "2024-01-15", "message": "Fix auth bug"}]}
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    # Normalize file path
    if Path(file_path).is_absolute():
        try:
            file_path = str(Path(file_path).relative_to(repo))
        except ValueError:
            return ToolResult.error(f"File path {file_path} is not within repo {repo}").to_json()

    cmd = [
        "git",
        "log",
        f"-n{limit}",
        "--follow",
        "--pretty=format:%H|%ae|%as|%s",
        "--",
        file_path,
    ]

    result = run_command(cmd, cwd=str(repo))

    if result["status"] != "success":
        return ToolResult.error(f"Failed to get history: {result['stderr']}").to_json()

    commits = []
    for line in result["stdout"].strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split("|", 3)
        if len(parts) >= 4:
            commits.append(
                {
                    "hash": parts[0],
                    "author": parts[1],
                    "date": parts[2],
                    "message": parts[3],
                },
            )

    return ToolResult.success(
        file_path=file_path,
        commits=commits,
        commit_count=len(commits),
    ).to_json()


def git_recent_commits(
    repo_path: str,
    limit: int = 30,
    branch: str = "HEAD",
) -> str:
    """Get recent commits from the repository.

    USE THIS TOOL:
    - To understand recent development activity
    - To identify active areas of the codebase
    - To see the general direction of development
    - To find commits relevant to a feature or bug

    DO NOT USE:
    - For file-specific history (use git_file_history instead)

    Returns recent commits from the specified branch with messages
    that provide context about development activity.

    Args:
        repo_path: Absolute path to the repository root.
        limit: Maximum commits to return (default 30).
        branch: Branch or ref to query (default HEAD).

    Returns:
        JSON with commits array containing hash, author, date, message,
        and files_changed count.

    Output Size: ~250 bytes per commit.

    Example success:
        {"status": "success", "branch": "main",
         "commits": [{"hash": "abc123", "author": "dev@example.com",
                      "date": "2024-01-15", "message": "Add feature X",
                      "files_changed": 5}]}
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    cmd = [
        "git",
        "log",
        f"-n{limit}",
        "--pretty=format:%H|%ae|%as|%s",
        "--shortstat",
        branch,
    ]

    result = run_command(cmd, cwd=str(repo))

    if result["status"] != "success":
        return ToolResult.error(f"Failed to get commits: {result['stderr']}").to_json()

    commits = []
    lines = result["stdout"].strip().split("\n")
    i = 0

    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        # Check if this is a commit line (contains pipe separators)
        if "|" in line:
            parts = line.split("|", 3)
            if len(parts) >= 4:
                commit = {
                    "hash": parts[0],
                    "author": parts[1],
                    "date": parts[2],
                    "message": parts[3],
                    "files_changed": 0,
                }

                # Look for stat line following commit
                if i + 1 < len(lines):
                    stat_line = lines[i + 1].strip()
                    # Parse "X files changed, Y insertions(+), Z deletions(-)"
                    files_match = re.search(r"(\d+) files? changed", stat_line)
                    if files_match:
                        commit["files_changed"] = int(files_match.group(1))
                        i += 1  # Skip the stat line

                commits.append(commit)
        i += 1

    return ToolResult.success(
        branch=branch,
        commits=commits,
        commit_count=len(commits),
    ).to_json()


def git_diff_file(
    repo_path: str,
    file_path: str,
    commit: str | None = None,
    context_lines: int = 3,
) -> str:
    """Get the diff for a specific file.

    USE THIS TOOL:
    - To see exact changes in a file
    - To understand what changed between commits
    - For code review or change analysis
    - To investigate recent modifications

    DO NOT USE:
    - For large binary files
    - When you need full file content (use read_file_bounded instead)

    Shows the unified diff for a file. Without a commit, shows unstaged changes.
    With a commit hash, shows changes introduced by that commit.

    Args:
        repo_path: Absolute path to the repository root.
        file_path: Path to the file (relative to repo root or absolute).
        commit: Optional commit hash to show changes from that commit.
        context_lines: Lines of context around changes (default 3).

    Returns:
        JSON with diff content and metadata.

    Output Size: Varies by change size, typically 1-10KB.

    Example success:
        {"status": "success", "file_path": "src/main.py",
         "commit": "abc123", "diff": "@@ -10,5 +10,7 @@..."}
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    # Normalize file path
    if Path(file_path).is_absolute():
        try:
            file_path = str(Path(file_path).relative_to(repo))
        except ValueError:
            return ToolResult.error(f"File path {file_path} is not within repo {repo}").to_json()

    if commit:
        # Show diff for specific commit
        cmd = [
            "git",
            "show",
            f"-U{context_lines}",
            "--pretty=format:",
            commit,
            "--",
            file_path,
        ]
    else:
        # Show unstaged changes
        cmd = [
            "git",
            "diff",
            f"-U{context_lines}",
            "--",
            file_path,
        ]

    result = run_command(cmd, cwd=str(repo), max_output=50_000)

    if result["status"] != "success":
        return ToolResult.error(f"Failed to get diff: {result['stderr']}").to_json()

    diff_content = result["stdout"].strip()

    if not diff_content:
        return ToolResult.success(
            file_path=file_path,
            commit=commit,
            diff="",
            note="No changes found",
        ).to_json()

    # Parse diff stats
    additions = len(re.findall(r"^\+[^+]", diff_content, re.MULTILINE))
    deletions = len(re.findall(r"^-[^-]", diff_content, re.MULTILINE))

    return ToolResult.success(
        file_path=file_path,
        commit=commit,
        diff=diff_content,
        additions=additions,
        deletions=deletions,
        truncated=result.get("truncated", False),
    ).to_json()


def _parse_blame_line(
    line: str,
    current_author: str,
    current_date: str,
) -> tuple[str, str]:
    """Parse a blame porcelain line and extract author/date info.

    Args:
        line: A line from git blame --line-porcelain output
        current_author: Current author being tracked
        current_date: Current date being tracked

    Returns:
        Tuple of (updated_author, updated_date)
    """
    import datetime

    if line.startswith("author-mail "):
        return line[12:].strip("<>"), current_date
    if line.startswith("author-time "):
        try:
            ts = int(line[12:].strip())
            date_str = datetime.datetime.fromtimestamp(ts, tz=datetime.UTC).strftime("%Y-%m-%d")
        except (ValueError, OSError):
            return current_author, "unknown"
        else:
            return current_author, date_str
    return current_author, current_date


def git_blame_summary(
    repo_path: str,
    file_path: str,
) -> str:
    """Get authorship summary for a file.

    USE THIS TOOL:
    - To identify who has expertise on a file
    - To understand code ownership distribution
    - To find the right person to ask about code
    - To see how recently different parts were modified

    DO NOT USE:
    - For files not tracked by git
    - When you need line-by-line attribution (use git blame directly)

    Provides a summary of who wrote which portions of a file,
    aggregated by author.

    Args:
        repo_path: Absolute path to the repository root.
        file_path: Path to the file (relative to repo root or absolute).

    Returns:
        JSON with author breakdown by lines owned.

    Output Size: ~100 bytes per author.

    Example success:
        {"status": "success", "file_path": "src/main.py", "total_lines": 150,
         "authors": [{"email": "dev@example.com", "lines": 100, "percentage": 66.7,
                      "last_commit_date": "2024-01-15"}]}
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    # Normalize file path
    if Path(file_path).is_absolute():
        try:
            file_path = str(Path(file_path).relative_to(repo))
        except ValueError:
            return ToolResult.error(f"File path {file_path} is not within repo {repo}").to_json()

    # Get blame output with email and date
    cmd = ["git", "blame", "--line-porcelain", file_path]
    result = run_command(cmd, cwd=str(repo), timeout=60)

    if result["status"] != "success":
        return ToolResult.error(f"Failed to get blame: {result['stderr']}").to_json()

    # Parse porcelain output
    author_stats: dict[str, dict[str, Any]] = {}
    total_lines = 0
    current_author = ""
    current_date = ""

    for line in result["stdout"].split("\n"):
        current_author, current_date = _parse_blame_line(line, current_author, current_date)

        if line.startswith("\t") and current_author:
            # Content line marks end of a blame entry
            total_lines += 1
            if current_author not in author_stats:
                author_stats[current_author] = {"lines": 0, "last_date": ""}
            author_stats[current_author]["lines"] += 1
            author_stats[current_author]["last_date"] = max(
                author_stats[current_author]["last_date"],
                current_date,
            )

    # Build summary sorted by lines
    authors = [
        {
            "email": email,
            "lines": data["lines"],
            "percentage": round(100 * data["lines"] / total_lines, 1) if total_lines > 0 else 0,
            "last_commit_date": data["last_date"],
        }
        for email, data in sorted(author_stats.items(), key=lambda x: x[1]["lines"], reverse=True)
    ]

    return ToolResult.success(
        file_path=file_path,
        total_lines=total_lines,
        authors=authors,
        author_count=len(authors),
    ).to_json()


def git_hotspots(
    repo_path: str,
    limit: int = 50,
    since: str | None = None,
) -> str:
    """Identify frequently changed files (change hotspots).

    USE THIS TOOL:
    - To find areas of high activity/churn
    - To identify potentially problematic code (frequent changes may indicate bugs)
    - To prioritize code review or refactoring efforts
    - To understand where development effort is concentrated

    DO NOT USE:
    - For small repositories with little history

    Analyzes git history to find files with the most commits,
    which often indicates areas of active development or instability.

    Args:
        repo_path: Absolute path to the repository root.
        limit: Maximum commits to analyze (default 50).
        since: Optional date filter (e.g., "2024-01-01", "6 months ago").

    Returns:
        JSON with hotspots ranked by commit frequency.

    Output Size: ~80 bytes per file.

    Example success:
        {"status": "success", "hotspots": [
            {"path": "src/auth.py", "commits": 25, "percentage": 50.0},
            {"path": "src/api.py", "commits": 15, "percentage": 30.0}
        ], "total_commits_analyzed": 50}

    Interpretation:
        - High commit files may need: better tests, refactoring, or documentation
        - Stable files (few commits) are often mature/well-designed
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    cmd = ["git", "log", f"-n{limit}", "--pretty=format:", "--name-only"]
    if since:
        cmd.extend(["--since", since])

    result = run_command(cmd, cwd=str(repo), timeout=60)

    if result["status"] != "success":
        return ToolResult.error(f"Failed to analyze history: {result['stderr']}").to_json()

    # Count file occurrences
    file_counter: Counter[str] = Counter()
    commit_count = 0

    lines = result["stdout"].strip().split("\n")
    in_commit = False

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            if in_commit:
                commit_count += 1
            in_commit = False
            continue
        in_commit = True
        file_counter[stripped] += 1

    # Account for last commit if file ends without blank line
    if in_commit:
        commit_count += 1

    hotspots = [
        {
            "path": path,
            "commits": count,
            "percentage": round(100 * count / commit_count, 1) if commit_count > 0 else 0,
        }
        for path, count in file_counter.most_common(30)
    ]

    logger.info(f"Found {len(hotspots)} hotspot files from {commit_count} commits")

    return ToolResult.success(
        hotspots=hotspots,
        total_commits_analyzed=commit_count,
        unique_files=len(file_counter),
    ).to_json()


def git_contributors(
    repo_path: str,
    limit: int = 100,
) -> str:
    """Get contributor statistics for the repository.

    USE THIS TOOL:
    - To identify key contributors and their areas of focus
    - To understand team structure and expertise distribution
    - To find domain experts for specific areas

    DO NOT USE:
    - When you only need file-specific authorship (use git_blame_summary instead)

    Args:
        repo_path: Absolute path to the repository root.
        limit: Maximum commits to analyze (default 100).

    Returns:
        JSON with contributors ranked by commit count.

    Output Size: ~100 bytes per contributor.

    Example success:
        {"status": "success", "contributors": [
            {"email": "dev1@example.com", "commits": 50, "percentage": 50.0,
             "first_commit": "2023-06-01", "last_commit": "2024-01-15"}
        ], "total_commits": 100}
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    cmd = [
        "git",
        "log",
        f"-n{limit}",
        "--pretty=format:%ae|%as",
    ]

    result = run_command(cmd, cwd=str(repo))

    if result["status"] != "success":
        return ToolResult.error(f"Failed to get contributors: {result['stderr']}").to_json()

    # Track commits and date ranges per author
    author_data: dict[str, dict[str, Any]] = {}
    total_commits = 0

    for line in result["stdout"].strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split("|", 1)
        if len(parts) >= 2:
            email, date = parts[0], parts[1]
            total_commits += 1

            if email not in author_data:
                author_data[email] = {"commits": 0, "first_date": date, "last_date": date}

            author_data[email]["commits"] += 1
            # Update date range
            author_data[email]["first_date"] = min(author_data[email]["first_date"], date)
            author_data[email]["last_date"] = max(author_data[email]["last_date"], date)

    contributors = [
        {
            "email": email,
            "commits": data["commits"],
            "percentage": round(100 * data["commits"] / total_commits, 1) if total_commits > 0 else 0,
            "first_commit": data["first_date"],
            "last_commit": data["last_date"],
        }
        for email, data in sorted(author_data.items(), key=lambda x: x[1]["commits"], reverse=True)
    ]

    return ToolResult.success(
        contributors=contributors,
        total_commits=total_commits,
        contributor_count=len(contributors),
    ).to_json()


# --------------------------------------------------------------------------- #
# Temporal signals (W2A)
#
# Twelve deterministic signals computed from git history without LLM
# invocations. One orchestration function (``compute_temporal_signals``)
# shares a single ``git log`` dump across most signal families to keep
# subprocess count O(1) in the number of files.
# --------------------------------------------------------------------------- #

# Conventional Commits type prefix (subject line only).
CC_RE = re.compile(
    r"^(build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test)"
    r"(?:\([\w\.\-/]+\))?(!)?: .+",
)

# Revert detection patterns.
_REVERT_SUBJECT_RE = re.compile(r'^Revert ".+"')
_REVERT_BODY_RE = re.compile(r"^This reverts commit ([0-9a-f]{7,40})\b", re.MULTILINE)
_REVERT_REFERENCE_RE = re.compile(
    r"This reverts commit [0-9a-f]{7,40} \(.+, \d{4}-\d{2}-\d{2}\)",
)

# Co-authored-by trailer.
_COAUTHOR_RE = re.compile(
    r"^Co-authored-by:\s*.+?<([^>]+)>\s*$",
    re.MULTILINE | re.IGNORECASE,
)

# Risk keywords (case-insensitive).
_RISK_KEYWORD_RE = re.compile(
    r"\b(hotfix|urgent|rollback|broken|oops|fixup|WIP|emergency)\b",
    re.IGNORECASE,
)

# Test filename recognition (for signal 8 self-pairing).
_TEST_FILE_RE = re.compile(
    r"(^|/)(tests?/|__tests__/)"  # under a tests/ directory
    r"|(^|/)test_[^/]+\.py$"  # python test_*.py
    r"|_test\.(py|go|ts|tsx|js|jsx)$"  # *_test.py/go/ts
    r"|\.test\.(ts|tsx|js|jsx)$"  # foo.test.ts
    r"|\.spec\.(ts|tsx|js|jsx)$"  # foo.spec.ts
    r"|Test\.java$",  # FooTest.java
)

# Field separator inside the header pass. Git guarantees commit
# messages don't contain raw null bytes, so %x00 is safe.
_FIELD_SEP = "\x00"
# Sentinel line marking each commit boundary in the files pass.
_FILES_MARKER = "___CPROBE_COMMIT___"

# Temporal signal numeric constants.
_SECONDS_PER_DAY = 86_400
# Window for classifying a fix commit as "following" a feature commit on the
# same file (signal 2). 48 hours is the empirical window from Nagappan/Ball
# defect-proneness research — wider windows conflate unrelated fixes.
_FIX_FOLLOW_FEAT_WINDOW_SECONDS = 48 * 3600
# Default half-life for exponential churn decay (signal 6). 90 days aligns
# with CodeScene's default for a 6-12 month risk horizon.
_DEFAULT_DECAY_HALF_LIFE_DAYS = 90


def _run_git(cmd: list[str], cwd: Path, timeout: int = 120) -> str | None:
    """Run a git command and return stdout, or None on any failure.

    Args:
        cmd: Git command and arguments.
        cwd: Working directory.
        timeout: Timeout in seconds.

    Returns:
        stdout string on success, None on any failure (empty repo, timeout, etc.).
    """
    try:
        result = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, OSError) as e:
        logger.debug(f"git subprocess failed: {' '.join(cmd[:3])} -> {e}")
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def _gini(counts: list[int]) -> float:
    """Compute the Gini coefficient of a list of non-negative counts.

    Uses the canonical pairwise mean-absolute-difference formula:

        G = sum_i sum_j |x_i - x_j| / (2 * n^2 * mean)

    Returns 0.0 for empty input or all-zero input (perfect equality).

    Args:
        counts: Non-negative integer counts (e.g., commits per author).

    Returns:
        Gini coefficient in [0.0, 1.0]. Higher = more inequality.
    """
    if not counts or sum(counts) == 0:
        return 0.0
    x = np.sort(np.asarray(counts, dtype=float))
    n = len(x)
    return float(np.sum(np.abs(np.subtract.outer(x, x))) / (2 * n**2 * x.mean()))


def _paired_test_file(path: str) -> str | None:
    """Predict the test file that pairs with a source file.

    Covers Python, JS/TS, Go, and Java conventions. Returns None if no
    canonical pairing applies (e.g. the file already looks like a test).

    Args:
        path: Source file path relative to repo root.

    Returns:
        Predicted test file path, or None.
    """
    p = Path(path)
    stem = p.stem
    ext = p.suffix

    if _TEST_FILE_RE.search(path):
        return None

    if ext == ".py":
        return f"tests/test_{stem}.py"
    if ext in {".ts", ".tsx", ".js", ".jsx"}:
        return str(p.with_name(f"{stem}.test{ext}"))
    if ext == ".go":
        return str(p.with_name(f"{stem}_test.go"))
    if ext == ".java":
        return str(p.with_name(f"{stem}Test.java"))
    return None


def _paired_candidates(path: str) -> list[str]:
    """Return all reasonable test-file candidates for a source path.

    A commit that touches any of the candidates counts as a test-paired commit.

    Args:
        path: Source file path relative to repo root.

    Returns:
        List of candidate test paths (may be empty).
    """
    p = Path(path)
    stem = p.stem
    ext = p.suffix
    if _TEST_FILE_RE.search(path):
        return []

    if ext == ".py":
        parts = p.parts
        # tests/test_foo.py or tests/<pkg>/test_foo.py
        candidates = [
            f"tests/test_{stem}.py",
            str(p.with_name(f"test_{stem}.py")),
            str(p.with_name(f"{stem}_test.py")),
        ]
        # tests/<pkg>/test_foo.py — strip leading "src" if present
        rel_parts = [part for part in parts[:-1] if part != "src"]
        if rel_parts:
            candidates.append("tests/" + "/".join([*rel_parts, f"test_{stem}.py"]))
        return candidates
    if ext in {".ts", ".tsx", ".js", ".jsx"}:
        return [
            str(p.with_name(f"{stem}.test{ext}")),
            str(p.with_name(f"{stem}.spec{ext}")),
            f"tests/{stem}.test{ext}",
            f"tests/{stem}.spec{ext}",
        ]
    if ext == ".go":
        return [str(p.with_name(f"{stem}_test.go"))]
    if ext == ".java":
        return [str(p.with_name(f"{stem}Test.java"))]
    return []


class _CommitRecord:
    """One parsed commit from the shared log dump.

    Attributes:
        sha: Full commit hash.
        subject: First line of commit message.
        body: Remaining message (may be empty).
        ct: Committer timestamp (UNIX seconds).
        email: Author email.
        files: Changed file paths (post-rename path for R entries).
        cc_type: Conventional-commit type keyword or None.
        is_merge: True if this is a merge commit.
    """

    __slots__ = ("body", "cc_type", "ct", "email", "files", "is_merge", "sha", "subject")

    def __init__(
        self,
        sha: str,
        subject: str,
        body: str,
        ct: int,
        email: str,
        files: list[str],
        *,
        is_merge: bool,
    ) -> None:
        self.sha = sha
        self.subject = subject
        self.body = body
        self.ct = ct
        self.email = email
        self.files = files
        self.is_merge = is_merge
        m = CC_RE.match(subject)
        self.cc_type = m.group(1) if m else None


def _parse_header_dump(stdout: str) -> dict[str, dict[str, Any]]:
    """Parse the ``-z`` header dump into a sha -> fields mapping.

    Format per record (NUL-terminated by ``-z``):
        ``sha\\x00subject\\x00body\\x00ct\\x00email\\x00parents``

    Git guarantees raw NUL bytes never appear inside commit messages,
    so splitting on ``\\x00`` is safe. The final record may or may not
    end with a trailing NUL — empty splits are dropped.

    Args:
        stdout: Raw log output.

    Returns:
        Mapping from commit SHA to ``{subject, body, ct, email, parents}``.
    """
    out: dict[str, dict[str, Any]] = {}
    if not stdout:
        return out

    # -z separates each record with a NUL. We request 6 fields joined by
    # NUL, so every record block spans exactly 6 NUL-separated fields.
    fields = stdout.split(_FIELD_SEP)
    _per_record = 6
    i = 0
    while i + _per_record <= len(fields):
        sha, subject, body, ct_s, email, parents = fields[i : i + _per_record]
        # The first field of the very first record may have a leading
        # newline; subsequent records will be prefixed with the trailing
        # newline from the previous record's last field. Strip.
        sha = sha.strip("\n")
        parents = parents.strip("\n")
        if not sha:
            i += _per_record
            continue
        try:
            ct = int(ct_s.strip())
        except ValueError:
            i += _per_record
            continue
        out[sha] = {
            "subject": subject,
            "body": body,
            "ct": ct,
            "email": email.strip(),
            "parents": parents,
        }
        i += _per_record
    return out


def _parse_files_dump(stdout: str) -> dict[str, list[str]]:
    """Parse the ``--name-status`` dump into a sha -> files mapping.

    Each commit block begins with a line of the form ``<marker><sha>``
    followed by tab-separated name-status lines. Rename entries
    (``R<similarity>\\told\\tnew``) record the post-rename path.

    Args:
        stdout: Raw log output.

    Returns:
        Mapping from commit SHA to list of changed file paths.
    """
    out: dict[str, list[str]] = {}
    if not stdout:
        return out

    current_sha: str | None = None
    for raw in stdout.splitlines():
        line = raw.rstrip("\n")
        if not line:
            continue
        if line.startswith(_FILES_MARKER):
            current_sha = line[len(_FILES_MARKER) :].strip()
            out.setdefault(current_sha, [])
            continue
        if current_sha is None:
            continue
        cols = line.split("\t")
        status = cols[0]
        _min_rename_cols = 3
        if status.startswith(("R", "C")) and len(cols) >= _min_rename_cols:
            out[current_sha].append(cols[2])
        elif len(cols) >= 2:
            out[current_sha].append(cols[1])
    return out


def _collect_log_dump(repo: Path, since_days: int) -> list[_CommitRecord]:
    """Run the shared ``git log`` dumps and build commit records.

    Uses TWO subprocess calls: one ``-z`` header dump and one
    ``--name-status`` dump. This preserves O(1) subprocess count per
    signal-family and avoids parsing ambiguity caused by newlines in
    commit bodies.

    Args:
        repo: Repo root.
        since_days: Lookback window in days (applied via ``--since``).

    Returns:
        Parsed list of commit records ordered newest-first (git default).
    """
    # Use git's ``%x00`` placeholder to emit NUL bytes — we can't pass
    # raw NUL through Python subprocess argv.
    header_fmt = "%H%x00%s%x00%b%x00%ct%x00%ae%x00%P"
    header_stdout = _run_git(
        [
            "git",
            "log",
            "--all",
            f"--since={since_days}.days.ago",
            "-z",
            f"--format={header_fmt}",
        ],
        repo,
        timeout=120,
    )
    if header_stdout is None:
        return []

    files_stdout = _run_git(
        [
            "git",
            "log",
            "--all",
            f"--since={since_days}.days.ago",
            "--name-status",
            f"--format={_FILES_MARKER}%H",
        ],
        repo,
        timeout=120,
    )
    if files_stdout is None:
        return []

    headers = _parse_header_dump(header_stdout)
    file_map = _parse_files_dump(files_stdout)

    records: list[_CommitRecord] = []
    for sha, hdr in headers.items():
        files = file_map.get(sha, [])
        is_merge = len(hdr["parents"].split()) > 1
        records.append(
            _CommitRecord(
                sha=sha,
                subject=hdr["subject"],
                body=hdr["body"],
                ct=hdr["ct"],
                email=hdr["email"],
                files=files,
                is_merge=is_merge,
            ),
        )
    return records


def _rename_history(repo: Path, path: str) -> list[dict[str, Any]]:
    """Collect rename entries for a single file via ``git log --follow``.

    Args:
        repo: Repo root.
        path: File path relative to repo root.

    Returns:
        List of ``{"old": ..., "new": ..., "similarity": int}`` entries.
    """
    stdout = _run_git(
        ["git", "log", "--follow", "--name-status", "--format=", "--", path],
        repo,
        timeout=30,
    )
    if not stdout:
        return []
    renames: list[dict[str, Any]] = []
    _min_rename_cols = 3
    for raw in stdout.splitlines():
        line = raw.strip()
        if not line or not line.startswith(("R", "C")):
            continue
        cols = line.split("\t")
        if len(cols) < _min_rename_cols:
            continue
        status = cols[0]
        try:
            similarity = int(status[1:]) if len(status) > 1 else 100
        except ValueError:
            similarity = 100
        renames.append({"old": cols[1], "new": cols[2], "similarity": similarity})
    return renames


def _branch_divergence(repo: Path, base_branch: str) -> dict[str, Any]:
    """Compute ahead/behind counts and changed files for each remote branch.

    Degrades gracefully when no remote refs are fetched (shallow clones,
    local-only repos, CI without ``git fetch --all``).

    Args:
        repo: Repo root.
        base_branch: Local base branch name (default ``main``).

    Returns:
        Dict with ``base``, ``branches`` list, and optional ``note`` field.
    """
    out: dict[str, Any] = {"base": base_branch, "branches": []}

    refs_stdout = _run_git(
        ["git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/"],
        repo,
        timeout=15,
    )
    if refs_stdout is None:
        out["note"] = "no fetched remotes -- run git fetch --all for branch divergence signals"
        return out

    refs = [r.strip() for r in refs_stdout.splitlines() if r.strip()]
    # Skip HEAD symrefs like "origin/HEAD" and bare remote roots (``origin``)
    # which resolve to the remote's default branch — already covered by the
    # corresponding named branch ref.
    refs = [r for r in refs if not r.endswith("/HEAD") and "/" in r]

    if not refs:
        out["note"] = "no fetched remotes -- run git fetch --all for branch divergence signals"
        return out

    branches: list[dict[str, Any]] = []
    for ref in refs:
        rev_stdout = _run_git(
            ["git", "rev-list", "--left-right", "--count", f"{base_branch}...{ref}"],
            repo,
            timeout=15,
        )
        if rev_stdout is None:
            continue
        parts = rev_stdout.strip().split()
        _rev_list_cols = 2
        if len(parts) != _rev_list_cols:
            continue
        try:
            behind = int(parts[0])
            ahead = int(parts[1])
        except ValueError:
            continue

        files_stdout = _run_git(
            ["git", "log", f"{base_branch}..{ref}", "--name-only", "--format="],
            repo,
            timeout=30,
        )
        overlap_files: list[str] = []
        if files_stdout:
            seen: set[str] = set()
            for raw in files_stdout.splitlines():
                fp = raw.strip()
                if fp and fp not in seen:
                    seen.add(fp)
                    overlap_files.append(fp)

        branches.append(
            {
                "name": ref,
                "ahead": ahead,
                "behind": behind,
                "overlap_files": overlap_files[:100],
            },
        )

    out["branches"] = branches
    return out


def _per_file_signals(
    records: list[_CommitRecord],
    repo: Path,
    half_life_days: int,
) -> list[dict[str, Any]]:
    """Compute per-file temporal signals from the shared commit dump.

    Args:
        records: Parsed commit records (chronologically ordered).
        repo: Repo root (for the per-file rename call).
        half_life_days: Exponential decay half-life in days.

    Returns:
        List of per-file signal dicts matching the git_temporal.json schema.
    """
    now = datetime.datetime.now(tz=datetime.UTC).timestamp()
    lam = math.log(2) / half_life_days

    # Aggregators keyed by file path.
    types: dict[str, Counter[str]] = defaultdict(Counter)
    decayed: dict[str, float] = defaultdict(float)
    revert_count: dict[str, int] = defaultdict(int)
    coauthors: dict[str, set[str]] = defaultdict(set)
    keywords: dict[str, set[str]] = defaultdict(set)
    authors: dict[str, Counter[str]] = defaultdict(Counter)
    timestamps: dict[str, list[int]] = defaultdict(list)
    total_commits: Counter[str] = Counter()
    last_fix_ts: dict[str, int] = {}
    author_last_ts: dict[str, dict[str, int]] = defaultdict(dict)

    # Commit history per file (chronological order, for signal 2).
    non_merge_history: dict[str, list[_CommitRecord]] = defaultdict(list)

    # Test-ratio helpers: per file, count commits that also touch a paired test.
    # First pass builds a map of file -> set of commit SHAs touching it.
    commits_touching: dict[str, set[str]] = defaultdict(set)

    # Git log is newest-first — iterate reversed for chronological order.
    for rec in reversed(records):
        is_revert_subj = bool(_REVERT_SUBJECT_RE.match(rec.subject))
        is_revert_body = bool(
            _REVERT_BODY_RE.search(rec.body) or _REVERT_REFERENCE_RE.search(rec.body),
        )
        is_revert = is_revert_subj or is_revert_body

        coauthor_emails = {m.group(1).lower() for m in _COAUTHOR_RE.finditer(rec.body)}
        keyword_hits = {m.group(1).lower() for m in _RISK_KEYWORD_RE.finditer(f"{rec.subject}\n{rec.body}")}

        weight = math.exp(-lam * max(0.0, (now - rec.ct) / _SECONDS_PER_DAY))

        for path in rec.files:
            commits_touching[path].add(rec.sha)
            total_commits[path] += 1
            if rec.cc_type:
                types[path][rec.cc_type] += 1
            if is_revert:
                revert_count[path] += 1
            decayed[path] += weight
            coauthors[path].update(coauthor_emails)
            keywords[path].update(keyword_hits)
            authors[path][rec.email] += 1
            timestamps[path].append(rec.ct)
            if rec.email:
                author_last_ts[path][rec.email] = max(
                    author_last_ts[path].get(rec.email, 0),
                    rec.ct,
                )
            if rec.cc_type == "fix":
                last_fix_ts[path] = max(last_fix_ts.get(path, 0), rec.ct)
            if not rec.is_merge:
                non_merge_history[path].append(rec)

    # Signal 9 (rename_history) is the slowest per-file computation: it spawns a
    # ``git log --follow`` subprocess per file. On repos with many files this
    # dominates wall time when done serially (one call in a sorted loop). We:
    #   1) short-circuit files with ``total_commits == 1`` — a rename requires
    #      at least two commits, so ``--follow`` cannot yield any entries.
    #   2) run the remaining calls through a ThreadPoolExecutor (I/O-bound git
    #      subprocesses; ``_run_git`` holds no shared mutable state).
    #   3) emit a progress log line every 25 completions or 30 s so the step
    #      is visible in long runs.
    # Output ordering is preserved: the main assembly loop below still iterates
    # ``sorted(total_commits.keys())`` and looks results up by path.
    sorted_paths = sorted(total_commits.keys())
    rename_paths = [p for p in sorted_paths if total_commits[p] > 1]
    rename_by_path: dict[str, list[dict[str, Any]]] = {}
    if rename_paths:
        max_workers = min(32, ((os.cpu_count() or 1) * 4))
        logger.info(
            f"Rename history: querying {len(rename_paths)} of {len(sorted_paths)} files "
            f"(skipped {len(sorted_paths) - len(rename_paths)} with total_commits==1, "
            f"workers={max_workers})",
        )
        start = time.monotonic()
        last_log = start
        done = 0
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(_rename_history, repo, p): p for p in rename_paths}
            for fut in as_completed(futures):
                path = futures[fut]
                rename_by_path[path] = fut.result()
                done += 1
                now_mono = time.monotonic()
                if done % 25 == 0 or (now_mono - last_log) >= 30.0:
                    rate = done / max(now_mono - start, 1e-6)
                    logger.info(
                        f"Rename history: {done}/{len(rename_paths)} files scanned ({rate:.1f} files/s)",
                    )
                    last_log = now_mono
        logger.info(
            f"Rename history: complete in {time.monotonic() - start:.2f}s ({len(rename_paths)} files)",
        )

    results: list[dict[str, Any]] = []
    for path in sorted_paths:
        # Signal 2: fix-follow-feat within 48h, using non-merge history only.
        hist = non_merge_history[path]
        fix_events = [r for r in hist if r.cc_type == "fix"]
        fix_after_feat = 0
        _48h = _FIX_FOLLOW_FEAT_WINDOW_SECONDS
        for f in fix_events:
            # Find the most recent prior feat within 48h on the same file.
            prior_feats = [r for r in hist if r.cc_type == "feat" and r.ct < f.ct and (f.ct - r.ct) <= _48h]
            if prior_feats:
                fix_after_feat += 1
        fix_density = round(fix_after_feat / len(fix_events), 3) if fix_events else 0.0

        # Signal 4: bus factor via Gini over last-year authors.
        author_counts = list(authors[path].values())
        n = len(author_counts)
        if n == 0:
            bus_factor = 1
        else:
            g = _gini(author_counts)
            bus_factor = 1 + round((1.0 - g) * n)

        # Signal 8: test-to-code commit ratio using path pairing.
        ratio = 0.0
        if _TEST_FILE_RE.search(path):
            ratio = 1.0
        else:
            candidates = _paired_candidates(path)
            src_commits = commits_touching[path]
            test_commits: set[str] = set()
            for cand in candidates:
                test_commits.update(commits_touching.get(cand, set()))
            paired_commits = src_commits & test_commits
            total = len(src_commits) + len(test_commits - src_commits)
            if total > 0:
                ratio = round(len(paired_commits) / total, 3)

        # Signal 10: commit interval gaps.
        ts_sorted = sorted(timestamps[path])
        max_gap_days = 0
        avg_gap_days = 0.0
        if len(ts_sorted) >= 2:
            gaps = [(ts_sorted[i + 1] - ts_sorted[i]) / _SECONDS_PER_DAY for i in range(len(ts_sorted) - 1)]
            max_gap_days = round(max(gaps))
            avg_gap_days = round(sum(gaps) / len(gaps), 2)

        # Signal 11: top contributor and their last seen.
        top_email = ""
        top_last_seen_days = 0
        if authors[path]:
            top_email = authors[path].most_common(1)[0][0]
            last_ts = author_last_ts[path].get(top_email, 0)
            if last_ts:
                top_last_seen_days = max(0, int((now - last_ts) / _SECONDS_PER_DAY))

        last_fix_age = 0
        if path in last_fix_ts:
            last_fix_age = max(0, int((now - last_fix_ts[path]) / _SECONDS_PER_DAY))

        # Signal 9: rename history. Populated in parallel above; single-commit
        # files get an empty list since a rename requires ≥2 commits.
        rename_hist = rename_by_path.get(path, [])

        results.append(
            {
                "path": path,
                "total_commits": total_commits[path],
                "commit_types": dict(types[path]),
                "decayed_churn": round(decayed[path], 3),
                "fix_density": fix_density,
                "bus_factor": bus_factor,
                "coauthor_count": len(coauthors[path]),
                "revert_count": revert_count[path],
                "risk_keywords": sorted(keywords[path]),
                "test_ratio": ratio,
                "rename_history": rename_hist,
                "max_gap_days": max_gap_days,
                "avg_gap_days": avg_gap_days,
                "top_contributor_email": top_email,
                "top_contributor_last_seen_days": top_last_seen_days,
                "last_fix_age_days": last_fix_age,
            },
        )

    return results


def compute_temporal_signals(
    repo_path: str,
    base_branch: str = "main",
    half_life_days: int = _DEFAULT_DECAY_HALF_LIFE_DAYS,
    since_days: int = 365,
) -> str:
    """Compute the 12 deterministic temporal git signals for every tracked file.

    Signals computed (see W2A brief):
        1. Commit-type classification (conventional commits).
        2. Fix-follow-feat density (48h window, no-merge history).
        3. Revert detection (subject + body, including --reference form).
        4. Bus factor per file via Gini of author commit distribution.
        5. Co-author trailer count.
        6. Exponentially-decayed churn (half-life = ``half_life_days``).
        7. Risk keyword hits (distinct).
        8. Test-to-code commit ratio using language-specific pair rules.
        9. Rename history via ``git log --follow --name-status``.
        10. Commit interval gaps (max/avg days).
        11. Author departure (top contributor last-seen age).
        12. Branch divergence (ahead/behind/overlap_files per remote ref).

    Args:
        repo_path: Absolute path to the repository root.
        base_branch: Base branch name used for divergence (default ``main``).
        half_life_days: Exponential decay half-life for signal 6 (default 90).
        since_days: Lookback window for the shared log dump (default 365).

    Returns:
        JSON string with status, ``generated_at``, ``decay_half_life_days``,
        ``base_branch``, ``branch_divergence``, and per-file ``files`` list.

    Example:
        >>> payload = json.loads(compute_temporal_signals("/path/to/repo"))
        >>> payload["files"][0]["bus_factor"]
        2
    """
    try:
        repo = validate_repo_path(repo_path)
    except ValidationError as e:
        return ToolResult.error(str(e)).to_json()

    generated_at = datetime.datetime.now(tz=datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    records = _collect_log_dump(repo, since_days)
    if not records:
        payload = {
            "generated_at": generated_at,
            "decay_half_life_days": half_life_days,
            "base_branch": base_branch,
            "branch_divergence": _branch_divergence(repo, base_branch),
            "files": [],
        }
        return ToolResult.success(**payload).to_json()

    files = _per_file_signals(records, repo, half_life_days)
    divergence = _branch_divergence(repo, base_branch)

    payload = {
        "generated_at": generated_at,
        "decay_half_life_days": half_life_days,
        "base_branch": base_branch,
        "branch_divergence": divergence,
        "files": files,
    }
    logger.info(f"Temporal signals: {len(files)} files from {len(records)} commits in {repo}")
    return ToolResult.success(**payload).to_json()


# Explicit re-export — kept JSON-only so the caller may write it verbatim.
__all__ = [
    "CC_RE",
    "compute_temporal_signals",
    "git_blame_summary",
    "git_contributors",
    "git_diff_file",
    "git_file_history",
    "git_files_changed_together",
    "git_hotspots",
    "git_recent_commits",
]
