# codeprobe MCP Server

codeprobe exposes its scan, verdict, detect, and index tools as an MCP server
for integration with AI assistants (Claude Code, Claude Desktop, Cursor, and
any other MCP-compatible client).

## Launching

```bash
# stdio (default — for Claude Code, Claude Desktop, etc.)
codeprobe mcp serve

# HTTP on 127.0.0.1
codeprobe mcp serve --http 4748
```

## Tools

| Tool | Purpose |
|---|---|
| `scan(path, scanners?, src_dir?)` | Run static analysis; returns a summary plus the full SARIF JSON |
| `verdict(path, base?, head?)` | Compute the 5-tier change verdict |
| `detect(path)` | Auto-detect languages, frameworks, IaC types, and source dirs |
| `check()` | Tool availability across the scanner catalog |
| `temporal_signals(path)` | Read `.codeprobe/git_temporal.json` |
| `list_scanners()` | Catalog metadata (category, languages, install command) |
| `index_status(path)` | Freshness + `heuristic_summary.json` snapshot |

All tools are read-only. No tool mutates the repo or writes outside
`.codeprobe/`. Every tool returns a JSON-serializable dict and handles
invalid paths gracefully with `{"error": "..."}` rather than raising.

## Claude Code registration

Add to `.claude/settings.json` (project) or `~/.claude/settings.json` (user):

```json
{
  "mcpServers": {
    "codeprobe": {
      "command": "codeprobe",
      "args": ["mcp", "serve"]
    }
  }
}
```

## Claude Desktop registration

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` on
macOS (equivalent path on Windows/Linux):

```json
{
  "mcpServers": {
    "codeprobe": {
      "command": "codeprobe",
      "args": ["mcp", "serve"]
    }
  }
}
```

## Design notes

- **Read-only surface.** No mutation tools (no write, apply_patch, etc.) —
  stdio is trust-on-first-use inside Claude Code, and codeprobe does not
  attempt to re-invent that boundary.
- **Single pipeline.** The MCP server embeds the same deterministic pipeline
  used by the CLI (`scan`, `verdict`, `detect`). There is no separate logic
  path to maintain.
- **In-process testing.** Tests use `fastmcp.Client(mcp)` as an async context
  manager — no subprocess, no port binding — so the full round trip is
  exercised in milliseconds.
- **Pinned runtime dep.** `fastmcp>=3.2.4` lives in the runtime dependency
  group (not dev), since the `codeprobe mcp serve` command is user-facing.
