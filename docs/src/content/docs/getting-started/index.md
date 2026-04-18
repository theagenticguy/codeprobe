---
title: Getting Started
description: Install codeprobe and pick the path that matches your use case.
sidebar:
  order: 1
---

codeprobe has four common entry points. Pick the one that matches what you need today.

---

## 1. Scan a repo for the first time

Install, point at a repo, read the SARIF.

```bash
uv tool install codeprobe
codeprobe scan /path/to/repo
```

Output lands in `.codeprobe/scan.sarif`. Exit 1 if any scanner produces error-level findings.

Continue with the [Quick Start](/codeprobe/getting-started/quick-start/).

---

## 2. Bootstrap a repo end-to-end

Generate `.codeprobe.toml`, git hooks, CI workflows, the Claude Code plugin, and the GitNexus graph in one command.

```bash
codeprobe bootstrap /path/to/repo
```

See the [bootstrap section of the README](https://github.com/theagenticguy/codeprobe#bootstrap) for the full stage list.

---

## 3. Wire codeprobe into CI

Already have a repo? Generate just the CI templates.

```bash
codeprobe ci-init .
```

The GitHub Actions workflow runs nightly full analysis, on-merge incremental indexing, and a PR verdict job that posts a markdown comment with reviewer recommendations. See [verdict](/codeprobe/user-guide/verdict/) for tier semantics.

---

## 4. Expose codeprobe to an AI assistant

Run codeprobe as an MCP server and point Claude Code or Claude Desktop at it.

```bash
codeprobe mcp serve
```

See the [MCP server guide](/codeprobe/user-guide/mcp-server/) for client registration and the 7 tool schemas.

---

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.13+ | codeprobe runtime |
| uv | Latest | Python package management |
| mise | Latest | Dev tool version management |
| Node.js | 22+ | GitNexus, repomix, TypeScript scanners, Spectral, knip |

Optional scanner CLIs are checked by `codeprobe check` and degrade gracefully if absent. See [Configuration](/codeprobe/getting-started/configuration/) for environment variables and `.codeprobe.toml` schema.

---

## Reading order

1. [Quick Start](/codeprobe/getting-started/quick-start/) — install → bootstrap → scan → verdict → MCP
2. [Configuration](/codeprobe/getting-started/configuration/) — `.codeprobe.toml`, env vars, mise tasks
3. [CLI Reference](/codeprobe/user-guide/cli-reference/) — every command, flag, exit code
4. [Scanner Catalog](/codeprobe/user-guide/scanners/) — 21 scanners
5. [Verdict engine](/codeprobe/user-guide/verdict/), [Temporal signals](/codeprobe/user-guide/temporal-signals/), [MCP server](/codeprobe/user-guide/mcp-server/)
