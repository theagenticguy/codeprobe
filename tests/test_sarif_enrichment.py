"""Tests for SARIF ``properties`` bag round-trip and enrichment pipeline."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from codeprobe.sarif import (
    ArtifactLocation,
    Location,
    Message,
    PhysicalLocation,
    Result,
    Run,
    SarifLog,
    Tool,
    ToolDriver,
)
from codeprobe.scanners.enrichment import enrich_with_properties

if TYPE_CHECKING:
    from pathlib import Path


def _make_log_with_result(uri: str = "src/foo.py") -> SarifLog:
    """Build a minimal SARIF log with a single result at ``uri``."""
    return SarifLog(
        runs=[
            Run(
                tool=Tool(driver=ToolDriver(name="test-scanner")),
                results=[
                    Result(
                        rule_id="X001",
                        level="warning",
                        message=Message(text="sample finding"),
                        locations=[
                            Location(
                                physical_location=PhysicalLocation(
                                    artifact_location=ArtifactLocation(uri=uri),
                                ),
                            ),
                        ],
                    ),
                ],
            ),
        ],
    )


def test_result_properties_roundtrip() -> None:
    """Properties on Result survive JSON dump/load via ``exclude_none=True``."""
    log = _make_log_with_result()
    log.runs[0].results[0].properties = {
        "codeprobe.blast_radius": 17,
        "codeprobe.churn_rank": 3,
    }

    dumped = log.model_dump_json(by_alias=True, exclude_none=True)
    parsed = json.loads(dumped)
    assert parsed["runs"][0]["results"][0]["properties"]["codeprobe.blast_radius"] == 17
    assert parsed["runs"][0]["results"][0]["properties"]["codeprobe.churn_rank"] == 3

    reparsed = SarifLog.model_validate_json(dumped)
    assert reparsed.runs[0].results[0].properties == {
        "codeprobe.blast_radius": 17,
        "codeprobe.churn_rank": 3,
    }


def test_run_properties_roundtrip() -> None:
    """Run-level properties survive serialization and round-trip parsing."""
    log = _make_log_with_result()
    log.runs[0].properties = {
        "codeprobe.enriched_at": "2026-04-18T10:30:00Z",
        "codeprobe.enrichment_version": "1.0",
        "codeprobe.sources": ["git_temporal.json"],
    }

    dumped = log.model_dump_json(by_alias=True, exclude_none=True)
    parsed = json.loads(dumped)
    assert parsed["runs"][0]["properties"]["codeprobe.enrichment_version"] == "1.0"
    assert parsed["runs"][0]["properties"]["codeprobe.sources"] == ["git_temporal.json"]


def test_properties_absent_when_unset() -> None:
    """``exclude_none=True`` must drop the ``properties`` key when unset."""
    log = _make_log_with_result()
    dumped = log.model_dump_json(by_alias=True, exclude_none=True)
    parsed = json.loads(dumped)
    assert "properties" not in parsed["runs"][0]
    assert "properties" not in parsed["runs"][0]["results"][0]


def test_enrich_passthrough_when_no_data(tmp_path: Path) -> None:
    """With no ``.codeprobe/`` artifacts, enrichment is a no-op."""
    log = SarifLog(runs=[Run(tool=Tool(driver=ToolDriver(name="t")), results=[])])
    enriched = enrich_with_properties(log, tmp_path)
    assert enriched.runs[0].properties is None


def test_enrich_with_temporal(tmp_path: Path) -> None:
    """When ``git_temporal.json`` is present, per-result signals are attached."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".codeprobe").mkdir()
    (repo / ".codeprobe" / "git_temporal.json").write_text(
        json.dumps(
            {
                "generated_at": "2026-04-18T10:00:00Z",
                "decay_half_life_days": 90,
                "base_branch": "main",
                "branch_divergence": {"base": "main", "branches": []},
                "files": [
                    {
                        "path": "src/foo.py",
                        "total_commits": 10,
                        "fix_density": 0.3,
                        "test_ratio": 0.5,
                        "decayed_churn": 5.0,
                        "bus_factor": 2,
                        "commit_types": {},
                        "coauthor_count": 0,
                        "revert_count": 0,
                        "risk_keywords": [],
                        "rename_history": [],
                        "max_gap_days": 0,
                        "avg_gap_days": 0.0,
                        "top_contributor_email": "x@y",
                        "top_contributor_last_seen_days": 0,
                        "last_fix_age_days": 0,
                    },
                ],
            },
        ),
    )

    log = _make_log_with_result(uri="src/foo.py")
    enriched = enrich_with_properties(log, repo)

    props = enriched.runs[0].results[0].properties
    assert props is not None
    assert props["codeprobe.temporal_fix_density"] == 0.3
    assert props["codeprobe.test_ratio"] == 0.5
    assert props["codeprobe.decayed_churn"] == 5.0
    assert props["codeprobe.bus_factor"] == 2
    assert props["codeprobe.churn_rank"] == 1

    run_props = enriched.runs[0].properties
    assert run_props is not None
    assert "codeprobe.enriched_at" in run_props
    assert run_props["codeprobe.enrichment_version"] == "1.0"
    assert "git_temporal.json" in run_props["codeprobe.sources"]


def test_enrich_with_hotspots_ranks_by_list_order(tmp_path: Path) -> None:
    """``git_hotspots.json`` list order maps 1:1 to ``codeprobe.churn_rank``."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".codeprobe").mkdir()
    (repo / ".codeprobe" / "git_hotspots.json").write_text(
        json.dumps(
            {
                "hotspots": [
                    {"path": "top.py", "commits": 50, "percentage": 30.0},
                    {"path": "second.py", "commits": 25, "percentage": 15.0},
                ],
            },
        ),
    )

    log = _make_log_with_result(uri="second.py")
    enriched = enrich_with_properties(log, repo)
    props = enriched.runs[0].results[0].properties
    assert props is not None
    assert props["codeprobe.churn_rank"] == 2


def test_enrich_unknown_path_emits_no_per_result_props(tmp_path: Path) -> None:
    """Results for files not in the temporal index get no per-result props."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".codeprobe").mkdir()
    (repo / ".codeprobe" / "git_hotspots.json").write_text(
        json.dumps({"hotspots": [{"path": "other.py", "commits": 5}]}),
    )

    log = _make_log_with_result(uri="unknown.py")
    enriched = enrich_with_properties(log, repo)

    # Run-level metadata still attaches even when per-result props are empty.
    assert enriched.runs[0].properties is not None
    assert enriched.runs[0].results[0].properties is None


def test_enrich_result_without_locations_is_skipped(tmp_path: Path) -> None:
    """Results with no locations must not raise and must not get properties."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".codeprobe").mkdir()
    (repo / ".codeprobe" / "git_hotspots.json").write_text(
        json.dumps({"hotspots": [{"path": "x.py", "commits": 1}]}),
    )

    log = SarifLog(
        runs=[
            Run(
                tool=Tool(driver=ToolDriver(name="t")),
                results=[
                    Result(
                        rule_id="X",
                        level="note",
                        message=Message(text="no location"),
                    ),
                ],
            ),
        ],
    )
    enriched = enrich_with_properties(log, repo)
    assert enriched.runs[0].results[0].properties is None
