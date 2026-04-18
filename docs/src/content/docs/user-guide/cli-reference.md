---
title: CLI Reference
description: Every codeprobe command with flags, exit codes, and artifact paths.
sidebar:
  order: 3
---

codeprobe exposes a [cyclopts](https://github.com/BrianPugh/cyclopts)-based CLI. Every command takes a path argument that defaults to the current directory.

---

## Global options

```
codeprobe [--debug] [--output-format {rich,json,plain}] [--version] [--help]
```

| Flag | Default | Description |
|---|---|---|
| `--debug` | `false` | Enable debug logging |
| `--output-format` | `rich` | Display format: `rich`, `json`, `plain` |
| `--version` | -- | Print version, exit 0 |
| `--help` | -- | Print help, exit 0 |

---

## `codeprobe scan`

Run static analysis scanners, produce merged SARIF.

```
codeprobe scan [PATH] [--src-dir DIR] [--output FILE]
               [--scanners NAME]... [--format {sarif,summary}]
```

| Flag | Default | Description |
|---|---|---|
| `PATH` | `.` | Repo root |
| `--src-dir` | `src/` | Source directory for linters and type checkers |
| `--output` | `<repo>/.codeprobe/scan.sarif` | SARIF output path |
| `--scanners` | all | **Repeatable** scanner name. See below |
| `--format` | `summary` | `sarif` (raw JSON to stdout) or `summary` (human-readable) |

The `--scanners` flag is repeatable, not comma-separated:

```bash
# Correct
codeprobe scan . --scanners ruff --scanners ty --scanners semgrep

# Incorrect (cyclopts treats "ruff,ty,semgrep" as a single name → KeyError)
codeprobe scan . --scanners ruff,ty,semgrep
```

Example:

```bash
codeprobe scan .
codeprobe scan . --format sarif > results.sarif
codeprobe scan . --scanners ruff --scanners betterleaks
codeprobe scan /path/to/repo --src-dir src/ --output /tmp/scan.sarif
```

**Artifacts:** writes `.codeprobe/scan.sarif` with codeprobe `properties` bags attached to every Result and Run (see [SARIF Extensions](/codeprobe/user-guide/sarif-extensions/)).

**Exit codes:** 0 if no error-level findings, 1 if any scanner produced error-level findings.

---

## `codeprobe index`

Build the deterministic index: GitNexus graph, git hotspots, co-changes, **12 temporal signals**, repomix signatures and orientation, semgrep + typecheck + lint + complexity + dead-code + deps, and `heuristic_summary.json`.

```
codeprobe index [PATH] [--output-dir DIR] [--quiet]
```

| Flag | Default | Description |
|---|---|---|
| `PATH` | `.` | Repo root |
| `--output-dir` | `<repo>/.codeprobe` | Index output directory |
| `--quiet` | `false` | Suppress progress logs |

**Artifacts:** `git_temporal.json`, `git_hotspots.json`, `git_cochanges.json`, `heuristic_summary.json`, `CONTEXT.orientation.md`, `CONTEXT.signatures.md`, `files.all.txt`, plus `.gitnexus/` at the repo root.

**Exit codes:** 0 on success; external tool failures are logged but not fatal.

---

## `codeprobe verdict`

Compute a 5-tier change verdict for the diff between `base` and `head`.

```
codeprobe verdict [PATH] [--base REF] [--head REF]
                  [--output-format {summary,json,markdown}]
                  [--exit-code] [--snapshot|--no-snapshot]
```

| Flag | Default | Description |
|---|---|---|
| `PATH` | `.` | Repo root |
| `--base` | `main` | Git base ref |
| `--head` | `HEAD` | Git head ref |
| `--output-format` | `summary` | `summary`, `json`, or `markdown` (PR comment body) |
| `--exit-code` | `false` | Exit with the tier-mapped exit code (0/1/1/2/3) instead of 0 |
| `--snapshot` | `true` | Persist a risk snapshot to `.codeprobe/history/` after computing |

Example:

```bash
codeprobe verdict . --base origin/main
codeprobe verdict . --output-format markdown > comment.md
codeprobe verdict . --output-format json > verdict.json
codeprobe verdict . --exit-code
```

**Tier-mapped exit codes** (when `--exit-code` is set):

| Tier | Exit |
|---|:---:|
| `auto_merge` | 0 |
| `single_review` | 1 |
| `dual_review` | 1 |
| `expert_review` | 2 |
| `block` | 3 |

**Artifacts:** `.codeprobe/history/risk_{timestamp}.json` (when `--snapshot`, default on). See [verdict engine](/codeprobe/user-guide/verdict/) for tier semantics, signals, and CI wiring.

---

## `codeprobe mcp serve`

Run the FastMCP server exposing 7 read-only tools.

```
codeprobe mcp serve [--http PORT]
```

| Flag | Default | Description |
|---|---|---|
| `--http` | unset | HTTP port on `127.0.0.1`. Omit for stdio transport |

Example:

```bash
codeprobe mcp serve                # stdio — Claude Code, Claude Desktop
codeprobe mcp serve --http 4748    # HTTP on 127.0.0.1:4748
```

See the [MCP server guide](/codeprobe/user-guide/mcp-server/) for tool schemas and client registration.

---

## `codeprobe detect`

Auto-detect languages, frameworks, IaC types, API contracts, manifest files, and source directories. Prints the `ProjectProfile` JSON to stdout.

```
codeprobe detect [PATH]
```

```bash
codeprobe detect .
```

Output shape:

```json
{
  "languages": ["python"],
  "frameworks": ["fastapi", "pydantic", "pytest"],
  "iac_types": ["docker"],
  "contracts": ["openapi"],
  "manifest_files": ["pyproject.toml"],
  "src_dirs": {"src": "python"}
}
```

See [project detection](/codeprobe/reference/project-detection/) for the full detection pipeline.

---

## `codeprobe init`

Generate `.codeprobe.toml` from the detected profile. Refuses to overwrite an existing file.

```
codeprobe init [PATH]
```

```bash
codeprobe init .
```

**Exit codes:** 0 on success, 1 if `.codeprobe.toml` already exists.

---

## `codeprobe ci-init`

Generate GitHub Actions and/or GitLab CI workflow templates.

```
codeprobe ci-init [PATH] [--provider {github,gitlab,both}]
```

| Flag | Default | Description |
|---|---|---|
| `--provider` | `both` | `github` (Actions), `gitlab` (CI), or `both` |

**Generated files:**

| Provider | Path |
|---|---|
| GitHub Actions | `.github/workflows/codeprobe-analysis.yml` |
| GitLab CI | `.codeprobe-ci.yml` |

Workflows wire three cadences: nightly full analysis, on-merge incremental index, and PR verdict with a markdown comment job. See [verdict](/codeprobe/user-guide/verdict/) for the PR-gate semantics.

---

## `codeprobe bootstrap`

Run the full setup pipeline: config + hooks + CI + plugin + GitNexus + CLAUDE.md.

```
codeprobe bootstrap [PATH] [--only STAGES] [--skip STAGES]
                    [--force] [--ci-provider {github,gitlab,both}]
```

| Flag | Default | Description |
|---|---|---|
| `--only` | empty | Comma-separated stages to run (`config`, `hooks`, `ci`, `plugin`, `gitnexus`, `claude-md`) |
| `--skip` | empty | Comma-separated stages to skip |
| `--force` | `false` | Overwrite existing files |
| `--ci-provider` | `both` | `github`, `gitlab`, or `both` |

```bash
codeprobe bootstrap .
codeprobe bootstrap . --only hooks,plugin
codeprobe bootstrap . --skip gitnexus --force
```

**Exit codes:** 0 on success, 1 if any stage failed.

---

## `codeprobe check`

Verify external tool availability. Three groups: core (required), analysis (optional), security (optional).

```
codeprobe check
```

| Group | Tools | Required |
|---|---|:---:|
| Core | `rg`, `gitnexus`, `repomix`, `npx` | Yes |
| Static analysis | `semgrep`, `ruff`, `ty`, `radon`, `vulture`, `pipdeptree` | No |
| Security | `betterleaks`, `bandit`, `osv-scanner` | No |

**Exit codes:** 0 if all required tools are present; 1 if any core tool is missing.
