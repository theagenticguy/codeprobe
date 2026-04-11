<p align="center">
  <img src="assets/social-preview.png" alt="codeprobe" width="100%">
</p>

<p align="center">
  <a href="https://github.com/theagenticguy/codeprobe/releases"><img src="https://img.shields.io/github/v/release/theagenticguy/codeprobe?style=flat-square&color=blue" alt="Release"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.13%2B-blue?style=flat-square&logo=python&logoColor=white" alt="Python 3.13+"></a>
  <a href="https://github.com/theagenticguy/codeprobe/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-green?style=flat-square" alt="License"></a>
  <a href="https://github.com/theagenticguy/codeprobe/actions"><img src="https://img.shields.io/github/actions/workflow/status/theagenticguy/codeprobe/ci.yml?style=flat-square&label=CI" alt="CI"></a>
  <a href="https://github.com/theagenticguy/codeprobe"><img src="https://img.shields.io/github/stars/theagenticguy/codeprobe?style=flat-square&color=yellow" alt="Stars"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/linter-ruff-purple?style=flat-square" alt="Ruff"></a>
  <a href="https://github.com/astral-sh/ty"><img src="https://img.shields.io/badge/types-ty-blue?style=flat-square" alt="ty"></a>
</p>

<p align="center"><strong>One command. 19 scanners. Full developer experience.</strong></p>

---

# codeprobe

codeprobe auto-detects your project, runs the right scanners, sets up git hooks, CI/CD, and a Claude Code plugin -- all from a single command. No configuration needed.

> [!NOTE]
> **Disclaimer:** The author is an AWS employee. This is **not** an official AWS project or service. It is not maintained, supported, or endorsed by AWS. The CLI and source code are provided **AS IS** without warranty of any kind.

---

## Getting Started

### Install

```bash
uv tool install codeprobe
```

### Option A: Full Setup (recommended)

One command sets up everything -- scanner config, git hooks, CI/CD, Claude Code plugin, and code intelligence:

```bash
codeprobe bootstrap .
```

That's it. Your project now has:

- `.codeprobe.toml` -- Scanner configuration tuned to your stack
- `lefthook.yml` -- Pre-commit and pre-push hooks (lint, typecheck, secrets)
- `.github/workflows/codeprobe-analysis.yml` -- CI/CD pipeline
- `.claude/plugins/codeprobe/` -- Claude Code plugin with `/probe`, `/configure`, `/interpret`
- `.gitnexus/` -- Code intelligence graph for impact analysis
- `CLAUDE.md` -- AI assistant instructions for your project

### Option B: Just Scan

Skip the setup. Run scanners directly:

```bash
codeprobe scan .
```

Output lands in `.codeprobe/scan.sarif`.

---

## What Does It Do?

codeprobe solves two problems for AI-assisted development:

**1. Quality awareness** -- "What's wrong with this code?"

Runs 19 static analysis scanners (lint, typecheck, SAST, secrets, dependency audit, dead code, complexity, IaC policy) and produces a single merged SARIF v2.1.0 report.

**2. Structural awareness** -- "What breaks if I change this?"

Integrates with [GitNexus](https://github.com/abhigyanpatwari/GitNexus) to build a code knowledge graph -- call chains, execution flows, blast radius analysis -- exposed via MCP tools to Claude Code and other AI assistants.

Together, an AI coding assistant knows both *what's broken* and *what else breaks when you fix it*.

```
                          AI Coding Assistant
                         /                   \
              Quality Layer              Structure Layer
              (codeprobe)                  (GitNexus)
                  |                            |
          19 scanners → SARIF        Tree-sitter → Knowledge Graph
          "X has a SQL injection"    "14 callers depend on X"
```

No AI agents. No runtime LLM calls. Pure deterministic analysis.

---

## Commands

### Everyday Use

| Command | What it does |
|---------|-------------|
| `codeprobe scan .` | Run all applicable scanners, produce merged SARIF |
| `codeprobe scan . --scanners ruff,ty` | Run specific scanners only |
| `codeprobe scan . --format sarif` | Raw SARIF JSON to stdout |

### Project Setup

| Command | What it does |
|---------|-------------|
| `codeprobe bootstrap .` | Full developer experience setup (config + hooks + CI + plugin + GitNexus + CLAUDE.md) |
| `codeprobe bootstrap . --only hooks,plugin` | Run specific bootstrap stages |
| `codeprobe bootstrap . --skip gitnexus` | Skip specific stages |
| `codeprobe init .` | Generate `.codeprobe.toml` only |
| `codeprobe ci-init .` | Generate CI/CD workflow files only |

### Diagnostics

| Command | What it does |
|---------|-------------|
| `codeprobe detect .` | Auto-detect project type (languages, frameworks, IaC) |
| `codeprobe check` | Verify external tool availability |
| `codeprobe index .` | Build deterministic code intelligence index |

---

## Scanners

19 scanners organized by category. `codeprobe detect` + `init` auto-selects the right ones.

| Scanner | Category | Scope | SARIF Native |
|---------|----------|-------|:------------:|
| **ruff** | lint | Python | Yes |
| **ty** | typecheck | Python | -- |
| **bandit** | SAST | Python | Yes |
| **vulture** | dead-code | Python | -- |
| **radon** | complexity | Python | -- |
| **biome** | lint | TypeScript / JS | -- |
| **tsc** | typecheck | TypeScript | -- |
| **semgrep** | SAST | All languages | Yes |
| **betterleaks** | secrets | All languages | Yes |
| **osv** | deps | All languages | Yes |
| **grype** | deps | All languages | Yes |
| **pip_audit** | deps | Python | -- |
| **npm_audit** | deps | TypeScript / JS | -- |
| **checkov** | SAST | Terraform, CFN, Docker, K8s | Yes |
| **tflint** | lint | Terraform | Yes |
| **hadolint** | lint | Dockerfiles | Yes |
| **trivy** | SAST | Terraform, Docker, K8s | Yes |
| **clamav** | SAST | All files | -- |
| **gitnexus** | graph | All languages | -- |

Scanners with native SARIF support emit it directly; the rest have their output converted by codeprobe.

---

## Bootstrap: What Gets Generated

Running `codeprobe bootstrap .` on a Python project with Docker produces:

### lefthook.yml (git hooks)

Dynamically composed from your detected stack. A Python project gets:

- **Pre-commit** (parallel): ruff check+fix, ruff format, ty typecheck, betterleaks secrets scan
- **Commit-msg**: Conventional commit validation (if commitizen detected)
- **Pre-push** (parallel): lint, format-check, typecheck, test, secrets, semgrep OWASP, bandit SAST

A TypeScript project gets biome instead of ruff, tsc instead of ty, etc. IaC projects get checkov, tflint, hadolint. All projects get betterleaks.

### CI/CD Workflows

Three analysis cadences:
- **Nightly**: Full analysis (risk profiles, patterns, temporal snapshots)
- **On-merge**: Incremental index (keeps structural graph current)
- **PR**: Fast change analysis with verdicts

### Claude Code Plugin

Skills installed into `.claude/plugins/codeprobe/`:

| Skill | What it does |
|-------|-------------|
| `/probe` | Run scanners and interpret findings in one shot |
| `/configure` | Auto-detect project, recommend scanners, generate config |
| `/interpret` | Read existing SARIF and explain findings in context |
| `/document` | Generate comprehensive codebase documentation (35+ cross-linked markdown files) |
| `/bootstrap` | Bootstrap the full developer experience from Claude Code |

Plus 8 specialized documentation agents (`doc-architecture`, `doc-analysis`, `doc-reference`, `doc-behavior`, `doc-specialized`, `doc-technical-debt`, `doc-diagrams`, `doc-migration`) and a review-before-commit hook.

#### Generate Codebase Documentation

After bootstrapping and indexing, generate a full documentation suite:

```bash
# In Claude Code:
/document                        # → .codeprobe/docs/ (default)
/document docs/                  # → custom output directory
/document --section architecture # → generate one section only
/document --refresh              # → update stale sections only
```

This produces 35+ cross-linked markdown files covering architecture, behavior, analysis, reference, diagrams (Mermaid), specialized docs, technical debt, and migration planning. Documentation is generated by dispatching specialized agents that use codeprobe index data, GitNexus code intelligence, and context7 library docs.

### CLAUDE.md

Project-specific instructions for AI assistants, with merge-safe `<!-- codeprobe:start -->` / `<!-- codeprobe:end -->` section markers. Includes scanner reference, hook summary, GitNexus usage guide.

---

## Configuration

Configuration is optional. codeprobe auto-detects everything. To override:

```bash
codeprobe init .
```

Generates `.codeprobe.toml`:

```toml
[project]
languages = ["python", "typescript"]
frameworks = ["fastapi", "react"]
iac_types = ["docker"]

[scanners]
# Uncomment to restrict to specific scanners:
# explicit = ["ruff", "ty", "semgrep", "bandit", "biome", "tsc"]

# Uncomment to disable specific scanners:
# disabled = ["vulture"]

# Uncomment to add extra scanners beyond auto-detection:
# extra = ["trivy"]

[src_dirs]
src = "src"  # python
frontend_src = "frontend/src"  # typescript
```

### Environment Variables

All env vars use the `CODEPROBE_` prefix:

| Variable | Default | Description |
|----------|---------|-------------|
| `CODEPROBE_DEBUG` | `false` | Enable debug logging |
| `CODEPROBE_LOG_LEVEL` | `INFO` | Log level |
| `CODEPROBE_OUTPUT_FORMAT` | `rich` | Output format (`rich`, `json`, `plain`) |

---

## Architecture

```
CLI (cyclopts)
  │
  ├── bootstrap ──→ detect → config → hooks → CI → plugin → gitnexus → CLAUDE.md
  │                  (full developer experience in one command)
  │
  ├── scan ────────→ detect → select scanners → run 19 scanners → merge SARIF
  │                                                                    │
  │                                                          .codeprobe/scan.sarif
  │
  ├── index ───────→ GitNexus analyze → git hotspots → repomix signatures
  │                                                          │
  │                                                .codeprobe/heuristic_summary.json
  │
  ├── detect ──────→ language + framework + IaC detection → ProjectProfile JSON
  │
  ├── init ────────→ detect → select_scanners → write .codeprobe.toml
  │
  ├── ci-init ─────→ generate GitHub Actions / GitLab CI workflows
  │
  └── check ───────→ verify external CLI tools installed
```

### Key Source Locations

| Path | Purpose |
|------|---------|
| `src/codeprobe/cli.py` | CLI entry point (cyclopts) |
| `src/codeprobe/bootstrap/` | One-command bootstrap pipeline (6 stages) |
| `src/codeprobe/detect.py` | Project type auto-detection |
| `src/codeprobe/scanners/catalog.py` | Declarative scanner catalog with hook metadata |
| `src/codeprobe/scanners/runner.py` | Scanner orchestrator |
| `src/codeprobe/scanners/*.py` | 19 individual scanner modules |
| `src/codeprobe/sarif.py` | SARIF v2.1.0 Pydantic models + merge |
| `src/codeprobe/indexer.py` | Deterministic index pipeline |
| `src/codeprobe/config.py` | Settings (pydantic-settings) |
| `src/codeprobe/tools/` | Discovery, git, search, shell utilities |
| `src/codeprobe/ci/` | CI/CD workflow templates |
| `src/codeprobe/verdict.py` | Verdict/scoring engine |

### How Scanning Works

1. **Detect** -- `detect_project()` scans for manifest files, file extensions, framework markers, and IaC patterns. Returns a `ProjectProfile` with languages, frameworks, IaC types, and source directories.

2. **Select** -- `select_scanners()` matches `ScannerSpec` entries from the catalog against the `ProjectProfile`. Cross-language scanners (semgrep, betterleaks, osv) always match. Language-specific scanners match on language overlap. IaC scanners match on IaC type overlap.

3. **Run** -- The runner imports each scanner module, invokes its `run()` function, and collects SARIF logs. Scanners run in sequence (many shell out to external CLIs).

4. **Merge** -- All individual SARIF logs are merged into a single `SarifLog` with one `Run` per scanner. Written to `.codeprobe/scan.sarif`.

### How Bootstrap Works

1. **Config** -- Runs detection, selects scanners, writes `.codeprobe.toml`
2. **Hooks** -- `HookComposer` reads `ScannerSpec.pre_commit_cmd` / `pre_push_cmd` fields, composes a `lefthook.yml` via Jinja2 template
3. **CI** -- Delegates to `ci/` module to render GitHub Actions and/or GitLab CI templates
4. **Plugin** -- Copies bundled plugin skeleton (skills, commands, agents, hooks) into `.claude/`, merges hook entries into `settings.json`
5. **GitNexus** -- Runs `npx gitnexus analyze --skip-agents-md` with 180s timeout
6. **CLAUDE.md** -- Renders Jinja2 template with project profile, merges into existing file using section markers

Each stage is independent. Use `--only` / `--skip` to run subsets. Existing files are skipped unless `--force` is passed (except plugin, which always updates, and settings.json, which always merges).

---

## Output Files

All outputs go to `.codeprobe/`:

| File | Description |
|------|-------------|
| `scan.sarif` | Merged SARIF v2.1.0 from all scanners |
| `heuristic_summary.json` | Compact index metrics (volume, health, git, graph) |
| `files.all.txt` | Complete file manifest |
| `git_hotspots.json` | Git churn analysis (most changed files) |
| `git_cochanges.json` | File co-change coupling data |

---

## Development

### Prerequisites

- **Python 3.13+** (managed via `mise`)
- **Node.js 22+** (managed via `mise`)
- **uv** for Python package management
- External CLIs (checked via `codeprobe check`): `rg`, `gitnexus`, `repomix`, `semgrep`, `bandit`, `osv-scanner`, `betterleaks`, etc.

### Setup

```bash
git clone https://github.com/theagenticguy/codeprobe.git
cd codeprobe
mise install
uv sync --all-groups
```

### Common Tasks

| Task | Command |
|------|---------|
| Run CLI | `uv run codeprobe` |
| Run all scanners | `mise run scan` |
| Quick scan (ruff+ty+betterleaks) | `mise run scan:quick` |
| Lint | `mise run lint` |
| Format | `mise run format` |
| Type check | `mise run typecheck` |
| Test | `mise run test` |
| All checks | `mise run check` |
| Build | `mise run build` |
| Commit (conventional) | `uv run cz commit` |

### Git Hooks (lefthook)

Enforced automatically:

- **pre-commit**: ruff check+fix, ruff format, ty check, betterleaks
- **commit-msg**: conventional commit validation (commitizen)
- **pre-push**: lint, format-check, typecheck, test, betterleaks, semgrep OWASP

### Code Style

- Line length: 120
- Python 3.13+ typing: `list[str]` not `List[str]`, `X | None` not `Optional[X]`
- Google-style docstrings
- `pathlib.Path` over `os.path`
- `from __future__ import annotations` in all modules

---

## Contributing

Contributions welcome. Please open an issue or pull request.

- All commits must follow [Conventional Commits](https://www.conventionalcommits.org/)
- Pre-commit hooks enforce lint, format, typecheck, and secret scanning
- Pre-push hooks run the full test suite

---

## Related Projects

- [GitNexus](https://github.com/abhigyanpatwari/GitNexus) -- Structural code intelligence (Tree-sitter parsing, knowledge graph, MCP tools)
- [repomix](https://github.com/yamadashy/repomix) -- Code bundling with Tree-sitter compression
- [ty](https://docs.astral.sh/ty/) -- Python type checker from Astral
- [ruff](https://docs.astral.sh/ruff/) -- Python linter and formatter from Astral
- [SARIF](https://sarifweb.azurewebsites.net/) -- Static Analysis Results Interchange Format (OASIS standard)

---

## License

Copyright 2025 Laith Al-Saadoon

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) for the full text.
