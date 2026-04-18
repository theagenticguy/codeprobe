"""SARIF v2.1.0 models and merge utilities.

Minimal Pydantic models for generating Static Analysis Results Interchange
Format (SARIF) output from code analysis tools. Follows the OASIS SARIF v2.1.0
specification: https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html

Example:
    >>> from codeprobe.sarif import SarifLog, Run, Result, new_run
    >>> run = new_run("my-tool", "1.0.0")
    >>> run.results.append(
    ...     Result(
    ...         rule_id="RULE001",
    ...         level="warning",
    ...         message=Message(text="Found issue"),
    ...     )
    ... )
    >>> log = SarifLog(runs=[run])
    >>> print(log.model_dump_json(indent=2, by_alias=True))
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from pathlib import Path

from pydantic import BaseModel, Field


class Message(BaseModel):
    """SARIF message object."""

    text: str


class ArtifactLocation(BaseModel):
    """SARIF artifactLocation object."""

    model_config = {"populate_by_name": True}

    uri: str
    uri_base_id: str | None = Field(default=None, alias="uriBaseId")


class Region(BaseModel):
    """SARIF region object (line/column range)."""

    model_config = {"populate_by_name": True}

    start_line: int | None = Field(default=None, alias="startLine")
    start_column: int | None = Field(default=None, alias="startColumn")
    end_line: int | None = Field(default=None, alias="endLine")
    end_column: int | None = Field(default=None, alias="endColumn")


class PhysicalLocation(BaseModel):
    """SARIF physicalLocation object."""

    model_config = {"populate_by_name": True}

    artifact_location: ArtifactLocation = Field(alias="artifactLocation")
    region: Region | None = None


class Location(BaseModel):
    """SARIF location object."""

    model_config = {"populate_by_name": True}

    physical_location: PhysicalLocation = Field(alias="physicalLocation")


class Rule(BaseModel):
    """SARIF reportingDescriptor (rule) object."""

    model_config = {"populate_by_name": True}

    id: str
    name: str | None = None
    short_description: Message | None = Field(default=None, alias="shortDescription")
    full_description: Message | None = Field(default=None, alias="fullDescription")
    help_uri: str | None = Field(default=None, alias="helpUri")


class ToolDriver(BaseModel):
    """SARIF toolComponent (driver) object."""

    model_config = {"populate_by_name": True}

    name: str
    version: str | None = None
    information_uri: str | None = Field(default=None, alias="informationUri")
    rules: list[Rule] = Field(default_factory=list)


class Tool(BaseModel):
    """SARIF tool object."""

    driver: ToolDriver


class Result(BaseModel):
    """SARIF result object (a single finding)."""

    model_config = {"populate_by_name": True}

    rule_id: str | None = Field(default=None, alias="ruleId")
    rule_index: int | None = Field(default=None, alias="ruleIndex")
    level: Literal["error", "warning", "note", "none"] = "warning"
    message: Message
    locations: list[Location] = Field(default_factory=list)
    properties: dict[str, Any] | None = Field(
        default=None,
        description="Extension properties bag (SARIF spec §3.8); codeprobe namespaces custom keys as codeprobe.*",
    )


class Run(BaseModel):
    """SARIF run object (one tool execution)."""

    tool: Tool
    results: list[Result] = Field(default_factory=list)
    properties: dict[str, Any] | None = Field(
        default=None,
        description="Run-level extension properties bag (SARIF spec §3.8)",
    )


class SarifLog(BaseModel):
    """Top-level SARIF log object."""

    schema_uri: str = Field(
        default="https://json.schemastore.org/sarif-2.1.0.json",
        alias="$schema",
    )
    version: str = "2.1.0"
    runs: list[Run] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Factory helpers
# ---------------------------------------------------------------------------


def new_run(tool_name: str, tool_version: str | None = None, *, info_uri: str | None = None) -> Run:
    """Create a new SARIF Run with an empty results list.

    Args:
        tool_name: Name of the analysis tool.
        tool_version: Version string.
        info_uri: URL for the tool's homepage.

    Returns:
        A Run with the tool driver pre-populated.
    """
    return Run(
        tool=Tool(
            driver=ToolDriver(
                name=tool_name,
                version=tool_version,
                information_uri=info_uri,
            ),
        ),
    )


def merge_sarif(*logs: SarifLog) -> SarifLog:
    """Merge multiple SARIF logs by concatenating their runs arrays.

    Args:
        *logs: SarifLog instances to merge.

    Returns:
        A single SarifLog with all runs combined.
    """
    all_runs: list[Run] = []
    for log in logs:
        all_runs.extend(log.runs)
    return SarifLog(runs=all_runs)


def write_sarif(log: SarifLog, path: Path) -> None:
    """Write a SarifLog to a JSON file.

    Args:
        log: The SARIF log to serialize.
        path: Output file path.
    """
    path.write_text(log.model_dump_json(indent=2, by_alias=True, exclude_none=True))


def read_sarif(path: Path) -> SarifLog:
    """Read a SARIF JSON file into a SarifLog.

    Args:
        path: Path to a .sarif JSON file.

    Returns:
        Parsed SarifLog.
    """
    data = json.loads(path.read_text())
    return SarifLog.model_validate(data)
