"""In-memory integration tests for the codeprobe FastMCP server.

Uses ``fastmcp.Client(mcp)`` as an async context manager — FastMCP 3.x
wires the client directly to the server in-process so no subprocess is
spawned. ``asyncio_mode = "auto"`` is already set in pyproject.toml, so
test functions can be declared ``async def`` without decorators.
"""

from __future__ import annotations

from pathlib import Path

from fastmcp import Client

from codeprobe.mcp.server import mcp


async def test_list_scanners_returns_catalog() -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("list_scanners", {})
        data = result.data
        assert "scanners" in data
        names = {s["name"] for s in data["scanners"]}
        assert "ruff" in names
        assert "semgrep" in names
        # Each entry carries the metadata downstream clients rely on.
        for entry in data["scanners"]:
            assert "category" in entry
            assert "languages" in entry
            assert "iac_types" in entry
            assert "sarif_native" in entry
            assert "install_cmd" in entry


async def test_check_returns_install_status() -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("check", {})
        data = result.data
        assert "tools" in data
        assert data["tools"], "expected non-empty tool catalog"
        for info in data["tools"].values():
            assert "installed" in info
            assert "install_cmd" in info
            assert "category" in info
            assert isinstance(info["installed"], bool)


async def test_detect_returns_profile_for_codeprobe_repo() -> None:
    # Use the codeprobe repo itself as a Python project fixture.
    repo_path = str(Path(__file__).resolve().parents[2])
    async with Client(mcp) as client:
        result = await client.call_tool("detect", {"path": repo_path})
        data = result.data
        assert "error" not in data
        assert "languages" in data
        assert "python" in data["languages"]


async def test_detect_invalid_path_returns_error() -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("detect", {"path": "/nonexistent/foo/bar"})
        assert "error" in result.data


async def test_temporal_signals_missing_returns_error(tmp_path: Path) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("temporal_signals", {"path": str(tmp_path)})
        assert "error" in result.data


async def test_index_status_missing_returns_missing(tmp_path: Path) -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("index_status", {"path": str(tmp_path)})
        assert result.data["status"] == "missing"
        assert "hint" in result.data


async def test_index_status_present_returns_summary(tmp_path: Path) -> None:
    # Simulate a populated .codeprobe index so the "present" branch exercises.
    out = tmp_path / ".codeprobe"
    out.mkdir()
    (out / "heuristic_summary.json").write_text('{"files": 42, "communities": 3}')

    async with Client(mcp) as client:
        result = await client.call_tool("index_status", {"path": str(tmp_path)})
        data = result.data
        assert data["status"] == "present"
        assert data["summary"] == {"files": 42, "communities": 3}
        assert isinstance(data["age_seconds"], int)
        assert data["age_seconds"] >= 0


async def test_verdict_invalid_path_returns_error() -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("verdict", {"path": "/nonexistent/foo/bar"})
        assert "error" in result.data


async def test_scan_invalid_path_returns_error() -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("scan", {"path": "/nonexistent/foo/bar"})
        assert "error" in result.data


async def test_server_advertises_seven_tools() -> None:
    async with Client(mcp) as client:
        tools = await client.list_tools()
        names = {t.name for t in tools}
        assert names == {
            "scan",
            "verdict",
            "detect",
            "check",
            "temporal_signals",
            "list_scanners",
            "index_status",
        }
