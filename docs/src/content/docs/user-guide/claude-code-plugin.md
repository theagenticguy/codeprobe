---
title: Claude Code Plugin
description: Using codeprobe as a Claude Code plugin with /probe, /configure, and /interpret skills.
sidebar:
  order: 5
---

codeprobe includes a Claude Code plugin that adds three slash commands for AI-assisted static analysis directly inside Claude Code.

---

## Installation

The plugin is bundled with the codeprobe repository at `.claude/plugins/codeprobe/`. To use it in a project:

1. Ensure the codeprobe CLI is installed: `uv tool install codeprobe`
2. The plugin is automatically loaded by Claude Code when the `.claude/plugins/codeprobe/plugin.json` file is present in the project

---

## Skills

### `/probe` -- Scan and interpret

Run a full codeprobe scan and interpret the results in one shot. Use when you want to understand the overall health of your codebase.

**What it does:**

1. Runs `uv run codeprobe scan .` to produce SARIF output at `.codeprobe/scan.sarif`
2. Analyzes and interprets the findings
3. Presents a structured report with findings, risk hotspots, and recommended actions

**When to use:** "probe my code", "scan and explain", "check my code", "what issues does my code have", "run static analysis", "find bugs"

**Options:**
- To scan only specific scanners: `uv run codeprobe scan . --scanners ruff,ty,semgrep`
- If the scan fails, run `uv run codeprobe check` first to verify tool availability
- If `.codeprobe/heuristic_summary.json` exists (from `codeprobe index`), the interpretation will be richer

---

### `/configure` -- Set up scanning

Configure codeprobe for the current repository. Auto-detects project type and generates configuration.

**What it does:**

1. Runs `uv run codeprobe detect .` to identify languages, frameworks, and IaC types
2. Provides recommendations for scanner configuration
3. Runs `uv run codeprobe check` to verify tool availability
4. Generates `.codeprobe.toml` and recommends tooling configuration

**When to use:** "configure codeprobe", "set up scanning", "initialize codeprobe", "what scanners should I use", "set up static analysis"

---

### `/interpret` -- Explain existing results

Interpret existing codeprobe scan results from a previous run.

**What it does:**

1. Reads `.codeprobe/scan.sarif` for SARIF findings
2. If available, reads `.codeprobe/heuristic_summary.json` for enriched context
3. Generates a structured markdown report with dashboard, critical findings, risk hotspots, and recommended actions

**When to use:** "interpret scan", "explain findings", "what did the scan find", "scan report", "show scan results", "analyze SARIF", "explain the errors"

---

## Workflow

A typical workflow with the Claude Code plugin:

```
/configure          # Detect project + generate .codeprobe.toml
/probe              # Run all scanners + interpret results
# ... make changes ...
/probe              # Re-scan to verify fixes
/interpret          # Re-read previous results without re-scanning
```
