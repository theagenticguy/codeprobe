---
title: MCP Server
description: Stdio and HTTP transports, 7 read-only tools, and Claude Code / Desktop registration.
sidebar:
  order: 8
---

`codeprobe mcp serve` runs a FastMCP 3.2.4 server that exposes codeprobe's read-only pipeline as MCP tools. Any MCP-compatible client — Claude Code, Claude Desktop, Cursor, custom agents — can call `scan`, `verdict`, `detect`, `check`, `temporal_signals`, `list_scanners`, and `index_status` against a target repo.

---

## Launching

```bash
# Stdio (default) — for Claude Code, Claude Desktop, and subprocess-style clients
codeprobe mcp serve

# HTTP on 127.0.0.1:<port>
codeprobe mcp serve --http 4748
```

Stdio is the default because MCP clients that embed servers as subprocesses (Claude Code, Claude Desktop) need stdin/stdout. HTTP is for local dashboards, remote agents, or testing via `curl`.

The HTTP server binds to `127.0.0.1` only. Exposing it to a network requires a reverse proxy.

---

## Tools

All 7 tools are read-only. No tool mutates the repo or writes outside `.codeprobe/`. Every tool returns a JSON-serializable dict. Invalid paths return `{"error": "..."}` rather than raising.

### `scan(path, scanners?, src_dir?)`

Run static analysis scanners and return a summary plus the full SARIF payload.

**Parameters:**

| Name | Type | Default | Description |
|---|---|---|---|
| `path` | string | -- | Absolute path to the repo root |
| `scanners` | string[] \| null | `null` | Explicit scanner names. `null` runs all applicable scanners |
| `src_dir` | string | `"src/"` | Source directory for linters and type checkers |

**Returns:**

```jsonc
{
  "total_findings": 6,
  "error_count": 1,
  "by_tool": { "ruff": 0, "ty": 3, "semgrep": 3 },
  "sarif": { /* full SarifLog */ }
}
```

### `verdict(path, base?, head?)`

Compute the 5-tier change verdict for a diff.

**Parameters:**

| Name | Type | Default | Description |
|---|---|---|---|
| `path` | string | -- | Absolute path to the repo root |
| `base` | string | `"main"` | Git base ref |
| `head` | string | `"HEAD"` | Git head ref |

**Returns:** A `VerdictResponse` dict (see [verdict](/codeprobe/user-guide/verdict/) for schema).

### `detect(path)`

Auto-detect project profile.

**Parameters:** `path` (string).

**Returns:** A `ProjectProfile` dict with `languages`, `frameworks`, `iac_types`, `contracts`, `manifest_files`, `src_dirs`.

### `check()`

Tool availability across the scanner catalog.

**Parameters:** none.

**Returns:**

```jsonc
{
  "tools": {
    "ruff": { "installed": true, "install_cmd": "uvx ruff", "category": "lint" },
    "openapi": { "installed": true, "install_cmd": "npx @stoplight/spectral-cli", "category": "api" }
  }
}
```

### `temporal_signals(path)`

Read `.codeprobe/git_temporal.json`. Returns `{"error": ...}` when the artifact is missing (call `codeprobe index` first).

**Returns:** Parsed `git_temporal.json` payload — `generated_at`, `decay_half_life_days`, `base_branch`, `branch_divergence`, and per-file `files` list. See [temporal signals](/codeprobe/user-guide/temporal-signals/) for per-file fields.

### `list_scanners()`

Catalog metadata for all 21 scanners.

**Returns:**

```jsonc
{
  "scanners": [
    {
      "name": "ruff",
      "category": "lint",
      "languages": ["python"],
      "iac_types": [],
      "sarif_native": true,
      "install_cmd": "uvx ruff"
    },
    /* ... 20 more */
  ]
}
```

### `index_status(path)`

Freshness + `heuristic_summary.json` snapshot.

**Returns:** When the artifact is present:

```jsonc
{
  "status": "present",
  "age_seconds": 3450,
  "summary": { /* heuristic_summary.json contents */ }
}
```

When missing:

```jsonc
{ "status": "missing", "hint": "run `codeprobe index /path/to/repo` first" }
```

---

## Claude Code registration

Add to `.claude/settings.json` (project) or `~/.claude/settings.json` (user):

```jsonc
{
  "mcpServers": {
    "codeprobe": {
      "command": "codeprobe",
      "args": ["mcp", "serve"]
    }
  }
}
```

After reloading, the tools show up as `mcp__codeprobe__scan`, `mcp__codeprobe__verdict`, etc.

---

## Claude Desktop registration

macOS path: `~/Library/Application Support/Claude/claude_desktop_config.json`. Windows / Linux have the equivalent per-platform path.

```jsonc
{
  "mcpServers": {
    "codeprobe": {
      "command": "codeprobe",
      "args": ["mcp", "serve"]
    }
  }
}
```

---

## Example session

```
> What's the verdict for the current PR against origin/main?

Calling mcp__codeprobe__verdict(path="/Users/me/work/my-app", base="origin/main", head="HEAD")

Verdict: single_review (confidence 72%)
  Blast radius: 12
  Signals:
    (!) churn_rate: 2 changed file(s) in top-10 hotspots
    (!) cross_community: spans 2 communities

  Recommended reviewers:
    - Alice <alice@example.com> (recent_contributor)

> OK, run all scanners first and check for any errors.

Calling mcp__codeprobe__scan(path="/Users/me/work/my-app")

6 findings (1 error, 5 warnings). The error is a semgrep
python.django.security.injection.sql.sql-injection in src/views.py:34.
```

---

## In-process testing

The MCP server is importable. For unit tests or local development, skip the subprocess and use `fastmcp.Client(mcp)` as an async context manager:

```python
import pytest
from fastmcp import Client

from codeprobe.mcp.server import mcp


@pytest.mark.asyncio
async def test_scan_tool(tmp_path):
    async with Client(mcp) as client:
        result = await client.call_tool("scan", {"path": str(tmp_path)})
        assert "by_tool" in result.data or "error" in result.data
```

No port binding, no subprocess — the full request/response round trip runs in milliseconds.

---

## Security posture

- **Read-only surface.** No write, patch, apply, or delete tools. stdio is trust-on-first-use inside Claude Code; codeprobe does not re-invent that boundary.
- **Single pipeline.** The server embeds the same deterministic pipeline the CLI runs. No separate logic path to audit.
- **Pinned runtime dep.** `fastmcp>=3.2.4` lives in the runtime dependency group — `codeprobe mcp serve` is user-facing, not dev-only.
- **Error handling by contract.** Every tool returns `{"error": "..."}` on invalid input rather than raising. Clients can rely on JSON shape.

---

## Source

`src/codeprobe/mcp/server.py` defines the 7 `@mcp.tool` functions and registers them on a `FastMCP("codeprobe")` instance. The `cli.py` `mcp serve` subcommand calls `mcp.run()` for stdio or `mcp.run(transport="http", host="127.0.0.1", port=PORT)` for HTTP.
