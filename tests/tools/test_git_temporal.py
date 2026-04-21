"""Tests for the W2A temporal git signals.

These tests exercise :func:`codeprobe.tools.git.compute_temporal_signals`
end-to-end through the ``git_repo_factory`` fixture. Each test is kept
short and focused on one signal so failures localize cleanly.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from codeprobe.tools.git import (
    _gini,
    _paired_candidates,
    compute_temporal_signals,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import Any


def _run_payload(repo: Path) -> dict[str, Any]:
    """Invoke compute_temporal_signals and return the decoded JSON payload."""
    raw = compute_temporal_signals(str(repo))
    return json.loads(raw)


def _file_entry(payload: dict[str, Any], path: str) -> dict[str, Any]:
    """Find a per-file entry in the payload by path."""
    for entry in payload.get("files", []):
        if entry.get("path") == path:
            return entry
    msg = f"path {path} not found in payload. files: {[f.get('path') for f in payload.get('files', [])]}"
    raise AssertionError(msg)


def test_commit_types_conventional(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Conventional-commit subjects map to per-type counters."""
    repo = git_repo_factory(
        [
            {"files": {"foo.py": "1\n"}, "message": "feat: initial foo"},
            {"files": {"foo.py": "2\n"}, "message": "fix: bug in foo"},
            {"files": {"foo.py": "3\n"}, "message": "refactor: tidy foo"},
            {"files": {"foo.py": "4\n"}, "message": "chore: rename foo internals"},
            {"files": {"foo.py": "5\n"}, "message": "docs: explain foo"},
        ],
    )
    payload = _run_payload(repo)
    entry = _file_entry(payload, "foo.py")
    assert entry["commit_types"] == {
        "feat": 1,
        "fix": 1,
        "refactor": 1,
        "chore": 1,
        "docs": 1,
    }
    assert entry["total_commits"] == 5


def test_revert_detection(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Both Revert subject and ``This reverts commit`` body mark a revert."""
    repo = git_repo_factory(
        [
            {"files": {"foo.py": "original\n"}, "message": "feat: create foo"},
            {
                "files": {"foo.py": "reverted\n"},
                "message": 'Revert "feat: create foo"\n\nThis reverts commit deadbeefdeadbeef.',
            },
        ],
    )
    payload = _run_payload(repo)
    entry = _file_entry(payload, "foo.py")
    assert entry["revert_count"] == 1


def test_fix_density_within_48h(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """A fix within 48h of a feat on the same file counts toward fix_density."""
    base = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    t0 = base.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    t_12h = (base + timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    t_72h = (base + timedelta(hours=72)).strftime("%Y-%m-%dT%H:%M:%S+00:00")

    repo = git_repo_factory(
        [
            {"files": {"foo.py": "v1\n"}, "message": "feat: add foo", "date": t0},
            {"files": {"foo.py": "v2\n"}, "message": "fix: patch foo", "date": t_12h},
            {"files": {"foo.py": "v3\n"}, "message": "fix: later patch", "date": t_72h},
        ],
    )
    payload = _run_payload(repo)
    entry = _file_entry(payload, "foo.py")
    # 2 fix commits total; 1 preceded by a feat within 48h.
    assert entry["fix_density"] == pytest.approx(0.5, abs=1e-3)


def _make_repo(base: Path, name: str, commits: list[dict[str, Any]]) -> Path:
    """Build a second isolated repo at ``base/name`` without the factory."""
    repo = base / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "--initial-branch=main", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=repo, check=True)
    import os as _os

    for commit in commits:
        for fpath, content in commit.get("files", {}).items():
            p = repo / fpath
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        env = _os.environ.copy()
        if (author := commit.get("author")) is not None:
            env["GIT_AUTHOR_NAME"] = author
            env["GIT_COMMITTER_NAME"] = author
        if (email := commit.get("author_email")) is not None:
            env["GIT_AUTHOR_EMAIL"] = email
            env["GIT_COMMITTER_EMAIL"] = email
        if (date := commit.get("date")) is not None:
            env["GIT_AUTHOR_DATE"] = date
            env["GIT_COMMITTER_DATE"] = date
        subprocess.run(
            ["git", "commit", "-m", commit["message"], "--quiet", "--allow-empty"],
            cwd=repo,
            check=True,
            env=env,
        )
    return repo


def test_bus_factor_skewed(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
    tmp_path: Path,
) -> None:
    """Concentrated author distribution yields a lower bus factor than even split."""
    skewed_commits = [
        {
            "files": {"foo.py": f"v{i}\n"},
            "message": f"chore: tweak {i}",
            "author": "Alice",
            "author_email": "alice@example.com",
        }
        for i in range(10)
    ]
    skewed_commits.append(
        {
            "files": {"foo.py": "final\n"},
            "message": "chore: bob tweak",
            "author": "Bob",
            "author_email": "bob@example.com",
        },
    )
    skewed_repo = git_repo_factory(skewed_commits)
    skewed_entry = _file_entry(_run_payload(skewed_repo), "foo.py")

    even_commits: list[dict[str, Any]] = [
        {
            "files": {"foo.py": f"a{i}\n"},
            "message": f"chore: alice {i}",
            "author": "Alice",
            "author_email": "alice@example.com",
        }
        for i in range(6)
    ]
    even_commits.extend(
        {
            "files": {"foo.py": f"b{i}\n"},
            "message": f"chore: bob {i}",
            "author": "Bob",
            "author_email": "bob@example.com",
        }
        for i in range(5)
    )
    even_repo = _make_repo(tmp_path, "even_repo", even_commits)
    even_entry = _file_entry(_run_payload(even_repo), "foo.py")

    assert skewed_entry["bus_factor"] < even_entry["bus_factor"]


def test_coauthor_parse(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Co-authored-by trailers populate the distinct co-author count."""
    repo = git_repo_factory(
        [
            {
                "files": {"foo.py": "v1\n"},
                "message": "feat: add foo\n\nCo-authored-by: Bob <bob@example.com>",
            },
        ],
    )
    entry = _file_entry(_run_payload(repo), "foo.py")
    assert entry["coauthor_count"] == 1


def test_decayed_churn_older_weighted_less(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
    tmp_path: Path,
) -> None:
    """An older commit contributes less decayed weight than a very recent one."""
    now = datetime.now(tz=UTC)
    t_recent = now.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    t_old = (now - timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%S+00:00")

    repo_recent = git_repo_factory(
        [
            {"files": {"foo.py": "v1\n"}, "message": "chore: r1", "date": t_recent},
        ],
    )
    repo_old = _make_repo(
        tmp_path,
        "old_repo",
        [
            {"files": {"foo.py": "v1\n"}, "message": "chore: o1", "date": t_old},
        ],
    )
    recent_entry = _file_entry(_run_payload(repo_recent), "foo.py")
    old_entry = _file_entry(_run_payload(repo_old), "foo.py")
    assert recent_entry["decayed_churn"] > old_entry["decayed_churn"]


def test_risk_keywords_case_insensitive(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Risk keywords are extracted case-insensitively and deduplicated."""
    repo = git_repo_factory(
        [
            {"files": {"foo.py": "v1\n"}, "message": "HOTFIX: urgent patch"},
        ],
    )
    entry = _file_entry(_run_payload(repo), "foo.py")
    assert set(entry["risk_keywords"]) == {"hotfix", "urgent"}


def test_test_ratio_python_pairing(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Commits touching both foo.py and tests/test_foo.py pair up."""
    repo = git_repo_factory(
        [
            {
                "files": {"foo.py": "v1\n", "tests/test_foo.py": "t1\n"},
                "message": "feat: add foo with test",
            },
            {
                "files": {"foo.py": "v2\n", "tests/test_foo.py": "t2\n"},
                "message": "fix: update foo and test",
            },
            {
                "files": {"foo.py": "v3\n"},
                "message": "chore: foo only",
            },
        ],
    )
    payload = _run_payload(repo)
    entry = _file_entry(payload, "foo.py")
    # 3 commits touch foo.py; 2 also touch tests/test_foo.py (which has 2 commits total,
    # all of which overlap). Union is 3, paired is 2 -> ratio 2/3.
    assert entry["test_ratio"] == pytest.approx(0.667, abs=1e-2)


def test_rename_history(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """A rename plus a modification leaves exactly one rename entry on the new path."""
    repo = git_repo_factory(
        [
            {"files": {"a.py": "original\n"}, "message": "create a"},
            {"rename": ("a.py", "b.py"), "message": "rename a to b"},
            {"files": {"b.py": "modified\n"}, "message": "modify b"},
        ],
    )
    payload = _run_payload(repo)
    entry = _file_entry(payload, "b.py")
    assert len(entry["rename_history"]) == 1
    rh = entry["rename_history"][0]
    assert rh["old"] == "a.py"
    assert rh["new"] == "b.py"
    assert isinstance(rh["similarity"], int)


def test_interval_gaps(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Three commits at 0, +1d, +11d, +14d -> gaps 1, 10, 3 -> max=10, avg=4.67."""
    t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    t1 = t0 + timedelta(days=1)
    t2 = t1 + timedelta(days=10)
    t3 = t2 + timedelta(days=3)
    dates = [t.strftime("%Y-%m-%dT%H:%M:%S+00:00") for t in (t0, t1, t2, t3)]

    repo = git_repo_factory(
        [
            {"files": {"foo.py": "v1\n"}, "message": "chore: c1", "date": dates[0]},
            {"files": {"foo.py": "v2\n"}, "message": "chore: c2", "date": dates[1]},
            {"files": {"foo.py": "v3\n"}, "message": "chore: c3", "date": dates[2]},
            {"files": {"foo.py": "v4\n"}, "message": "chore: c4", "date": dates[3]},
        ],
    )
    entry = _file_entry(_run_payload(repo), "foo.py")
    assert entry["max_gap_days"] == 10
    assert entry["avg_gap_days"] == pytest.approx(4.67, abs=1e-2)


def test_author_departure(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """A single contributor whose last commit is today has last_seen_days ~ 0."""
    now = datetime.now(tz=UTC)
    t_old = (now - timedelta(days=200)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    t_now = now.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    repo = git_repo_factory(
        [
            {
                "files": {"foo.py": "v1\n"},
                "message": "chore: old",
                "author_email": "alice@example.com",
                "date": t_old,
            },
            {
                "files": {"foo.py": "v2\n"},
                "message": "chore: recent",
                "author_email": "alice@example.com",
                "date": t_now,
            },
        ],
    )
    entry = _file_entry(_run_payload(repo), "foo.py")
    assert entry["top_contributor_email"] == "alice@example.com"
    assert entry["top_contributor_last_seen_days"] <= 1


def test_branch_divergence_no_remotes(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Local-only repos return an explanatory note, never an exception."""
    repo = git_repo_factory(
        [
            {"files": {"foo.py": "v1\n"}, "message": "chore: initial"},
        ],
    )
    payload = _run_payload(repo)
    div = payload["branch_divergence"]
    assert div["base"] == "main"
    assert div["branches"] == []
    assert "note" in div


def test_branch_divergence_with_remote(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
    tmp_path: Path,
) -> None:
    """With a fetched remote branch diverged from main, ahead/behind populate."""
    repo = git_repo_factory(
        [
            {"files": {"foo.py": "v1\n"}, "message": "chore: initial"},
            {"files": {"foo.py": "v2\n"}, "message": "chore: second"},
        ],
    )
    # Create a bare "remote" and push main to it.
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", str(remote), "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", str(remote)], check=True)
    subprocess.run(["git", "-C", str(repo), "push", "-q", "origin", "main"], check=True)

    # Create a feature branch with an extra commit and push it.
    subprocess.run(
        ["git", "-C", str(repo), "checkout", "-q", "-b", "feature-x"],
        check=True,
    )
    (repo / "bar.py").write_text("bar\n")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-qm", "feat: add bar", "--allow-empty"],
        check=True,
    )
    subprocess.run(["git", "-C", str(repo), "push", "-q", "origin", "feature-x"], check=True)
    # Return to main so base branch resolves.
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "main"], check=True)
    # Fetch so origin/feature-x exists as a remote ref locally.
    subprocess.run(["git", "-C", str(repo), "fetch", "-q", "--all"], check=True)

    payload = _run_payload(repo)
    div = payload["branch_divergence"]
    branches = div["branches"]
    assert any(b["name"] == "origin/feature-x" for b in branches)
    feat = next(b for b in branches if b["name"] == "origin/feature-x")
    assert feat["ahead"] >= 1
    assert "bar.py" in feat["overlap_files"]


def test_gini_basic() -> None:
    """Gini sanity: equal distribution -> 0, single-dominant -> close to 1."""
    assert _gini([]) == 0.0
    assert _gini([5, 5, 5, 5]) == pytest.approx(0.0, abs=1e-9)
    skew = _gini([100, 1, 1, 1])
    assert skew > 0.5


def test_paired_candidates_python() -> None:
    """Python source file maps to tests/test_<stem>.py among candidates."""
    candidates = _paired_candidates("src/pkg/foo.py")
    assert "tests/test_foo.py" in candidates
    assert _paired_candidates("tests/test_foo.py") == []


def test_rename_history_empty_for_single_commit_files(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Files with exactly one commit get rename_history=[] without spawning git log --follow.

    Regression test for the parallel + short-circuit optimization: single-commit
    files cannot participate in a rename (a rename requires ≥2 commits), so the
    per-file git subprocess is skipped.
    """
    repo = git_repo_factory(
        [
            {
                "files": {f"m{i}.py": f"v{i}\n" for i in range(8)},
                "message": "chore: bulk create",
            },
        ],
    )
    payload = _run_payload(repo)
    # Every file should be present with rename_history == [].
    assert len(payload["files"]) == 8
    for entry in payload["files"]:
        assert entry["total_commits"] == 1
        assert entry["rename_history"] == []


def test_per_file_signals_deterministic_ordering(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Parallel rename_history does not reorder output.

    Output order must remain ``sorted(total_commits.keys())`` regardless of
    ThreadPoolExecutor completion order.
    """
    repo = git_repo_factory(
        [
            {
                "files": {
                    "z.py": "1\n",
                    "a.py": "1\n",
                    "m.py": "1\n",
                    "b.py": "1\n",
                },
                "message": "chore: initial",
            },
            {"files": {"z.py": "2\n"}, "message": "chore: touch z"},
            {"files": {"a.py": "2\n"}, "message": "chore: touch a"},
            {"files": {"m.py": "2\n"}, "message": "chore: touch m"},
            {"files": {"b.py": "2\n"}, "message": "chore: touch b"},
        ],
    )
    first = _run_payload(repo)
    second = _run_payload(repo)
    paths_first = [e["path"] for e in first["files"]]
    paths_second = [e["path"] for e in second["files"]]
    # Lexicographic ordering.
    assert paths_first == sorted(paths_first)
    # Repeated runs return identical output (determinism gate for snapshot users).
    assert paths_first == paths_second
    assert first["files"] == second["files"]


def test_rename_history_matches_serial_reference(
    git_repo_factory: Callable[[list[dict[str, Any]]], Path],
) -> None:
    """Parallel rename_history output matches the serial reference (_rename_history)."""
    from codeprobe.tools.git import _rename_history

    repo = git_repo_factory(
        [
            {"files": {"old_name.py": "original content\n" * 20}, "message": "create"},
            {"rename": ("old_name.py", "new_name.py"), "message": "rename"},
            {"files": {"new_name.py": "modified content\n" * 20}, "message": "modify"},
            # Extra unrelated files with multiple commits to exercise the pool.
            {"files": {"other.py": "v1\n"}, "message": "create other"},
            {"files": {"other.py": "v2\n"}, "message": "touch other"},
        ],
    )
    payload = _run_payload(repo)
    entry = _file_entry(payload, "new_name.py")
    expected = _rename_history(repo, "new_name.py")
    # Compare via canonical JSON so dict key order doesn't mask parity.
    assert json.dumps(entry["rename_history"], sort_keys=True) == json.dumps(expected, sort_keys=True)
    assert len(entry["rename_history"]) >= 1
