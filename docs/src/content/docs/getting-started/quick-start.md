---
title: Quick Start
description: Install, bootstrap, scan, verdict, and MCP server — end to end.
sidebar:
  order: 2
---

Get from zero to a full SARIF scan, a verdict, and a running MCP server in ten minutes.

---

## 1. Install

```bash
uv tool install codeprobe
codeprobe --version
```

---

## 2. Detect the project

```bash
codeprobe detect .
```

Emits a `ProjectProfile` JSON to stdout:

```json
{
  "languages": ["python", "typescript"],
  "frameworks": ["fastapi", "pytest", "react"],
  "iac_types": ["docker"],
  "contracts": ["openapi"],
  "manifest_files": ["pyproject.toml", "package.json"],
  "src_dirs": {"src": "python", "frontend/src": "typescript"}
}
```

The `contracts` field is populated when an OpenAPI 3.x (`openapi:` key) or Swagger 2.0 (`swagger:` key) document is found in the repo root, `docs/`, or `api/`.

---

## 3. Scan

```bash
codeprobe scan .
```

Writes merged SARIF v2.1.0 to `.codeprobe/scan.sarif` and prints a per-scanner summary:

```
Codeprobe Scanner
  Repository: /path/to/repo
  Source dir: src/
  Scanners: all

Scan Results:
  ✓ ruff: 0 findings
  ⚠ ty: 3 warnings
  ⚠ semgrep: 1 errors, 2 warnings
  ✓ betterleaks: 0 findings

  Total: 6 findings (1 errors, 5 warnings)
  SARIF: /path/to/repo/.codeprobe/scan.sarif
```

The `--scanners` flag is repeated, not comma-separated:

```bash
codeprobe scan . --scanners ruff --scanners ty --scanners semgrep
codeprobe scan . --format sarif > results.sarif
```

---

## 4. Index

```bash
codeprobe index .
```

Runs the 16-step index pipeline: file manifest, language detection, GitNexus analyze, git hotspots, co-changes, **12 temporal signals**, repomix signatures + orientation, BM25 prebuild, semgrep auto + OWASP, typecheck, lint, complexity, dead code, dependencies, and a `heuristic_summary.json` rollup.

The temporal signals land in `.codeprobe/git_temporal.json`. See [temporal signals](/codeprobe/user-guide/temporal-signals/) for the schema.

---

## 5. Verdict

```bash
codeprobe verdict . --base origin/main --head HEAD
```

Prints a 5-tier verdict with confidence, top signals, recommended reviewers, and rationale:

```
Verdict: SINGLE REVIEW
  Confidence: 72%  Exit code: 1  Freshness: current
  Files changed: 4  Blast radius: 12  Communities: 2

Top signals:
  ! churn_rate: 2 changed file(s) are top-10 hotspots: src/verdict.py, tests/test_verdict.py
  !! cross_community: Changes span 2 GitNexus communities: verdict, scanners

Recommended reviewers:
  - Laith Al-Saadoon <laith@example.com> (recent_contributor)
```

For CI:

```bash
codeprobe verdict . --output-format markdown > comment.md     # PR comment body
codeprobe verdict . --exit-code                               # 0/1/2/3 per tier
codeprobe verdict . --output-format json > verdict.json       # full VerdictResponse
```

---

## 6. Initialize config (optional)

```bash
codeprobe init .
```

Writes `.codeprobe.toml` from the detected profile. Commit it.

---

## 7. Run as MCP server

```bash
codeprobe mcp serve                 # stdio — for Claude Code, Claude Desktop
codeprobe mcp serve --http 4748     # HTTP on 127.0.0.1:4748
```

Register with Claude Code by adding this to `.claude/settings.json`:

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

See the [MCP server guide](/codeprobe/user-guide/mcp-server/) for tool schemas and client snippets.

---

## 8. Bootstrap a whole repo

Single command — wires `.codeprobe.toml`, `lefthook.yml`, CI workflows, the Claude Code plugin, GitNexus, and `CLAUDE.md`:

```bash
codeprobe bootstrap .
codeprobe bootstrap . --only hooks,plugin
codeprobe bootstrap . --skip gitnexus --force
```

---

## 9. Verify tools

```bash
codeprobe check
```

Exits 1 if a required core tool (`rg`, `gitnexus`, `repomix`, `npx`) is missing.

---

## Next

- [Configuration](/codeprobe/getting-started/configuration/) — `.codeprobe.toml`, env vars, mise tasks
- [Scanner catalog](/codeprobe/user-guide/scanners/) — all 21 scanners
- [CLI reference](/codeprobe/user-guide/cli-reference/) — every command, flag, exit code
- [Verdict engine](/codeprobe/user-guide/verdict/) — tier semantics, CI wiring
- [MCP server](/codeprobe/user-guide/mcp-server/) — transports, tool schemas, client registration
