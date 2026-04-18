---
title: Claude Code Plugin
description: Skills, agents, hooks, MCP server, and how the plugin ships.
sidebar:
  order: 9
---

The bundled Claude Code plugin (v1.1.1) wires 6 skills, 9 agents, one PostToolUse hook, and the MCP server into a project's `.claude/` directory.

---

## Installation

The plugin lives at `src/codeprobe/bootstrap/templates/claude-plugin/`. `codeprobe bootstrap .` installs it to `.claude/plugins/codeprobe/`:

- If the repo has no `.claude/` yet, a symlink is created to the bundled template.
- If it exists, the bootstrap merges entries into `.claude/settings.json`.

Verify the install:

```bash
mise run bootstrap:verify      # diffs installed plugin against template
mise run plugin:version-check  # asserts plugin.json + marketplace.json match
```

---

## Skills

| Skill | Purpose |
|---|---|
| `/probe` | Run all scanners and interpret findings in one shot |
| `/configure` | Auto-detect project, recommend scanners, generate `.codeprobe.toml` |
| `/interpret` | Read existing SARIF and explain findings in context |
| `/document` | Dispatch 8 documentation agents, produce 35+ cross-linked markdown files |
| `/bootstrap` | Run the full bootstrap pipeline from inside Claude Code |
| `/trust-model` | Surface the deterministic-analysis trust boundary and data flow |

Every SKILL.md is normalized with an imperative-verb description, a DO-NOT-use clause, an output path, and an Acceptance section. The `mise run test:skills` task asserts this shape across all six skills.

---

## Agents

9 specialized agents sit alongside the skills and are dispatched by `/document`:

| Agent | Purpose |
|---|---|
| `doc-architecture` | Three-layer architecture, data-flow diagrams |
| `doc-analysis` | Scanner output interpretation |
| `doc-reference` | API / CLI / env var reference |
| `doc-behavior` | Runtime behavior, side effects, error modes |
| `doc-specialized` | Domain-specific notes (MCP, SARIF, GitNexus) |
| `doc-technical-debt` | Tech debt surfaced from scanners + temporal signals |
| `doc-diagrams` | Mermaid diagrams for architecture pages |
| `doc-migration` | Migration notes between versions |
| `interpreter` | Reads existing SARIF and explains findings |

---

## PostToolUse hook: `post-tool-use-gitnexus.sh`

Fires after every Bash tool call inside Claude Code. When the command matches `^(cd [^;]+ && )?git (commit|merge)\b`, the hook launches `gitnexus analyze` in the background via `nohup` so the graph stays current without blocking the tool response.

The hook emits a single JSON line with a `systemMessage` only when a reindex is actually launched. It is silent on the no-op path (non-git commands, or if `jq` is unavailable).

Source: `src/codeprobe/bootstrap/templates/claude-plugin/hooks/post-tool-use-gitnexus.sh`.

---

## MCP server

Register `codeprobe mcp serve` as a Claude Code MCP server by adding the block below to `.claude/settings.json` (or `~/.claude/settings.json` for user-level):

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

The server exposes 7 read-only tools. Full schemas and per-tool examples: [MCP server](/codeprobe/user-guide/mcp-server/).

---

## Workflow

Typical session:

```
/configure          # detect + generate .codeprobe.toml
/probe              # run all scanners + interpret results
# ... make changes ...
/probe              # re-scan to verify fixes
/interpret          # re-read prior SARIF without re-scanning
/document           # produce 35+ cross-linked doc pages
/trust-model        # review the trust boundary before shipping
```

With the MCP server registered, the same `/probe`, `/verdict`, and `/index` operations are callable programmatically from any MCP-speaking agent without loading the skills.

---

## Bundled files

```
.claude/plugins/codeprobe/
├── plugin.json
├── skills/
│   ├── bootstrap/SKILL.md
│   ├── configure/SKILL.md
│   ├── document/SKILL.md
│   ├── interpret/SKILL.md
│   │   └── references/
│   ├── probe/SKILL.md
│   └── trust-model/SKILL.md
├── agents/
│   ├── doc-architecture.md
│   ├── doc-analysis.md
│   ├── doc-reference.md
│   ├── doc-behavior.md
│   ├── doc-specialized.md
│   ├── doc-technical-debt.md
│   ├── doc-diagrams.md
│   ├── doc-migration.md
│   └── interpreter.md
└── hooks/
    └── post-tool-use-gitnexus.sh
```
