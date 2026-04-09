---
title: Getting Started
description: Install codeprobe and run your first scan in under 5 minutes.
sidebar:
  order: 1
---

Get codeprobe running on your project and producing SARIF output in minutes.

---

## What codeprobe does

codeprobe has three missions:

### 1. Shift-left static analysis

Run 19 scanners across linting, type checking, SAST, secret detection, dependency auditing, complexity analysis, and dead code detection. Results are merged into a single SARIF v2.1.0 report that integrates with GitHub Code Scanning, VS Code, and CI/CD pipelines.

### 2. Code context for AI assistants

The `index` command builds a deterministic structural graph of your codebase using GitNexus, git history analysis, and static scanners. This produces a compact `heuristic_summary.json` that AI coding assistants can consume for richer code understanding.

### 3. Config-driven trust model

Auto-detect your project's languages, frameworks, and IaC types. Select scanners automatically or lock them down via `.codeprobe.toml`. Generate CI/CD workflows with `ci-init` so analysis runs on every PR, merge, and nightly cadence.

---

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.13+ | Runtime for codeprobe CLI |
| uv | Latest | Python package management |
| mise | Latest | Dev tool version management |
| Node.js | 22+ | Required for GitNexus, repomix, and TypeScript scanners |

Optional scanner CLIs (checked via `codeprobe check`):

- **ripgrep** (`rg`) -- fast file search
- **repomix** -- code bundling and signatures
- **gitnexus** -- structural code graph
- **semgrep** -- SAST pattern matching
- **bandit** -- Python security analysis
- **osv-scanner** -- dependency vulnerability scanning
- **vulture** -- dead code detection
- **radon** -- cyclomatic complexity analysis
- **betterleaks** -- secret detection

---

## Next steps

- [Quick Start](quick-start.md) -- Install and scan in 5 minutes
- [Configuration](configuration.md) -- Customize with `.codeprobe.toml` and environment variables
