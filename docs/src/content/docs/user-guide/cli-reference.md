---
title: CLI Reference
description: All 6 codeprobe CLI commands with flags, options, and examples.
sidebar:
  order: 3
---

codeprobe provides 6 commands via a [cyclopts](https://github.com/BrianPugh/cyclopts)-based CLI.

---

## Global options

```
codeprobe [--debug] [--output-format {rich,json,plain}] [--version] [--help]
```

| Flag | Default | Description |
|---|---|---|
| `--debug` | `false` | Enable debug output for verbose logging and diagnostics |
| `--output-format` | `rich` | Format for output display: `rich`, `json`, or `plain` |
| `--version` | -- | Show version and exit |
| `--help` | -- | Show help and exit |

---

## `codeprobe scan`

Run static analysis scanners and produce SARIF output.

```bash
codeprobe scan [PATH] [--src-dir SRC_DIR] [--output FILE] [--scanners LIST] [--format FORMAT]
```

| Argument/Flag | Default | Description |
|---|---|---|
| `PATH` | `.` (current directory) | Path to the repository to scan |
| `--src-dir` | `src/` | Source directory relative to repo root (for linters/type checkers) |
| `--output` | `<repo>/.codeprobe/scan.sarif` | Output file path for SARIF results |
| `--scanners` | all | Comma-separated list of scanners to run (e.g., `ruff,ty,semgrep`) |
| `--format` | `summary` | Output format: `sarif` (full SARIF JSON to stdout) or `summary` (human-readable) |

**Examples:**

```bash
# Scan current directory with all auto-detected scanners
codeprobe scan .

# Run only specific scanners
codeprobe scan . --scanners ruff,ty,semgrep

# Output raw SARIF to stdout
codeprobe scan . --format sarif

# Write SARIF to a custom path
codeprobe scan . --output results.sarif

# Specify source directory for linters
codeprobe scan /path/to/repo --src-dir src/
```

**Exit codes:** Returns exit code 1 if any scanner produces error-level findings.

---

## `codeprobe index`

Build a deterministic index without LLM calls.

```bash
codeprobe index [PATH] [--output-dir DIR] [--quiet]
```

| Argument/Flag | Default | Description |
|---|---|---|
| `PATH` | `.` (current directory) | Path to the repository to index |
| `--output-dir` | `<repo>/.codeprobe` | Output directory for the code graph |
| `--quiet` | `false` | Suppress all output except errors |

Runs GitNexus indexing, git history analysis, and static scanners to produce artifacts for agent consumption. Writes `heuristic_summary.json` to the output directory.

**Examples:**

```bash
# Index current repository
codeprobe index .

# Index with custom output directory
codeprobe index . --output-dir ./output

# Quiet mode for CI/CD
codeprobe index . --quiet
```

---

## `codeprobe detect`

Detect project type and output a JSON ProjectProfile.

```bash
codeprobe detect [PATH]
```

| Argument/Flag | Default | Description |
|---|---|---|
| `PATH` | `.` (current directory) | Path to the repository to detect |

Scans the repository for languages, frameworks, IaC types, manifest files, and source directories. Prints the result as JSON to stdout.

**Examples:**

```bash
# Detect project profile
codeprobe detect .

# Detect a remote repository
codeprobe detect /path/to/repo
```

**Output format:**

```json
{
  "languages": ["python"],
  "frameworks": ["fastapi", "pydantic", "pytest"],
  "iac_types": ["docker"],
  "manifest_files": ["pyproject.toml"],
  "src_dirs": {"src": "python"}
}
```

---

## `codeprobe init`

Initialize codeprobe for a repository by generating `.codeprobe.toml`.

```bash
codeprobe init [PATH]
```

| Argument/Flag | Default | Description |
|---|---|---|
| `PATH` | `.` (current directory) | Path to the repository to initialize |

Runs project detection, selects recommended scanners, and writes a `.codeprobe.toml` config file. If the file already exists, it is not overwritten -- delete it first to regenerate.

**Examples:**

```bash
# Initialize configuration
codeprobe init .

# Initialize a specific repository
codeprobe init /path/to/repo
```

---

## `codeprobe ci-init`

Generate CI/CD workflow files for automated analysis.

```bash
codeprobe ci-init [PATH] [--provider {github,gitlab,both}]
```

| Argument/Flag | Default | Description |
|---|---|---|
| `PATH` | `.` (current directory) | Path to the repository |
| `--provider` | `both` | CI/CD provider: `github` (Actions), `gitlab` (CI), or `both` |

Creates workflow templates with three cadences:
- **Nightly** -- Full analysis (risk profiles, patterns, temporal snapshots)
- **On-merge** -- Incremental index (keeps structural graph current)
- **PR** -- Fast change analysis against cached context

**Examples:**

```bash
# Generate both GitHub Actions and GitLab CI workflows
codeprobe ci-init .

# GitHub Actions only
codeprobe ci-init . --provider github

# GitLab CI only
codeprobe ci-init . --provider gitlab
```

**Generated files:**

| Provider | File |
|---|---|
| GitHub Actions | `.github/workflows/codeprobe-analysis.yml` |
| GitLab CI | `.codeprobe-ci.yml` |

---

## `codeprobe check`

Check availability of external tool dependencies.

```bash
codeprobe check
```

No arguments. Verifies that all CLI tools used by the indexer and scanner pipeline are installed. Tools are grouped into three categories:

| Group | Required | Tools |
|---|---|---|
| **Core** | Yes | ripgrep, gitnexus, repomix, npx |
| **Static analysis** | No | semgrep, ruff, ty, radon, vulture, pipdeptree |
| **Security scanners** | No | betterleaks, bandit, osv-scanner |

**Exit codes:** Returns exit code 1 if any required (core) tool is missing.
