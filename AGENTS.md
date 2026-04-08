# codeprobe

CLI tool that runs static analysis on codebases and produces SARIF v2.1.0
output for CI/CD pipelines and AI coding assistants.

## Architecture

Three commands: deterministic index, multi-scanner scan (SARIF output), and CI/CD template generation.
No AI agents, no MCP server, no runtime LLM calls.

```
CLI (cyclopts) → index (deterministic, ~30-90s)
                    ├── GitNexus analyze (structural code graph)
                    ├── git hotspot + co-change analysis
                    ├── repomix signatures + orientation
                    ├── static scanners (semgrep, typecheck, lint, complexity, dead code)
                    └── heuristic_summary.json (compact metrics)

              → scan (all scanners, SARIF v2.1.0 output)
                    ├── ruff (lint + style)
                    ├── ty (type checking)
                    ├── semgrep (SAST patterns)
                    ├── bandit (Python security)
                    ├── betterleaks (secret detection)
                    ├── osv (dependency vulnerabilities)
                    ├── vulture (dead code)
                    ├── radon (cyclomatic complexity)
                    ├── gitnexus (structural code graph)
                    └── merged SARIF report

              → check (tool availability checker)

              → ci-init (CI/CD workflow template generation)

Multi-Repo Registry (~/.codeprobe/registry.json)
```

### Key source locations

| Path | What |
|------|------|
| `src/codeprobe/cli.py` | CLI entry point: `index`, `scan`, `check`, `ci-init` commands |
| `src/codeprobe/config.py` | Settings via pydantic-settings, `CODEPROBE_` prefix |
| `src/codeprobe/sarif.py` | SARIF v2.1.0 Pydantic models + merge utility |
| `src/codeprobe/scanners/` | 10 scanner modules + runner orchestrator |
| `src/codeprobe/indexer.py` | Deterministic index pipeline (GitNexus + git + static scanners) |
| `src/codeprobe/tools/discovery.py` | ripgrep, repomix utility functions |
| `src/codeprobe/tools/git.py` | Git history analysis utility functions |
| `src/codeprobe/tools/search/` | BM25 ranked text search |
| `src/codeprobe/tools/shell_tool.py` | Shell execution utility |
| `src/codeprobe/mcp/registry.py` | Multi-repo registry with lazy graph cache |
| `src/codeprobe/models/output.py` | Output models |
| `src/codeprobe/verdict.py` | (future) Verdict/scoring logic |
| `src/codeprobe/temporal.py` | (future) Temporal workflow integration |

### Module categories

- **Scanners** (10): `ruff`, `ty`, `semgrep`, `bandit`, `betterleaks`, `osv`, `vulture`, `radon`, `gitnexus` + `runner` orchestrator
- **Discovery** (11): `create_file_manifest`, `repomix_orientation`, `repomix_bundle`, `repomix_bundle_with_context`, `repomix_compressed_signatures`, `repomix_json_export`, `repomix_split_bundle`, `rg_search`, `write_file`, `write_file_list`, `read_file_bounded`
- **Search** (1): `bm25_search` (BM25 ranked text search via rank_bm25)
- **Git** (7): `git_hotspots`, `git_files_changed_together`, `git_blame_summary`, `git_file_history`, `git_contributors`, `git_recent_commits`, `git_diff_file`
- **Shell** (1): `shell` in `tools/shell_tool.py`

### State management

- **Heuristic summary**: `.codeprobe/heuristic_summary.json` (compact index metrics)
- **Registry**: `~/.codeprobe/registry.json` with lazy graph cache (5-min TTL) in `mcp/registry.py`
- **BM25 index cache**: Module-level `_indexes` dict in `tools/search/`
- **Config**: Cached singleton via `get_settings()` with `@lru_cache`

## Patterns and conventions

### Plain functions (no decorators)

Tool modules (`tools/discovery.py`, `tools/git.py`, `tools/shell_tool.py`) contain
plain Python functions. There are no agent framework decorators (`@tool`, `@mcp.tool`).
Functions return JSON strings or dicts. Error responses use `{"status": "error", "message": "..."}`.

### Pydantic models use custom base classes

- `FrozenModel`: Immutable, for data transfer (output models, graph nodes/edges)
- `StrictModel`: Mutable, for internal state

Both are in `models/base.py`. Use `FrozenModel` for new data models.

## Development

### Prerequisites

- Python 3.13+ (managed via `mise`)
- Node.js 22+ (managed via `mise`)
- `uv` for Python package management
- External CLIs: `rg` (ripgrep), `repomix`, `gitnexus` (GitNexus CLI for code graph indexing)
- Scanner CLIs (optional, checked via `check` command): `semgrep`, `bandit`, `osv-scanner`, `vulture`, `radon`

### Commands

| Task | Command |
|------|---------|
| Install all deps | `mise run install:all` |
| Install Python deps | `mise run install` |
| Run CLI | `uv run codeprobe` |
| Index a repo | `uv run codeprobe index /path/to/repo` |
| Run all scanners | `uv run codeprobe scan .` |
| Run specific scanners | `uv run codeprobe scan . --scanners ruff,ty` |
| Raw SARIF to stdout | `uv run codeprobe scan . --format sarif` |
| Check tool availability | `uv run codeprobe check` |
| Generate CI/CD workflows | `uv run codeprobe ci-init .` |
| Run all scanners (mise) | `mise run scan` |
| Scanners → SARIF file | `mise run scan:sarif` |
| Fast scanners only | `mise run scan:quick` |
| Lint (Python) | `mise run lint` |
| Format (Python) | `mise run format` |
| Type check (Python) | `mise run typecheck` |
| Test | `mise run test` |
| All checks | `mise run check` |
| Build | `mise run build` |
| Commit | `uv run cz commit` |
| Bump + tag | `uv run cz bump` then `git push origin <tag>` |

### Git hooks (lefthook)

Hooks are enforced automatically. Do not skip them.

- **pre-commit**: ruff check+fix, ruff format, ty check, betterleaks
- **commit-msg**: conventional commit validation via commitizen
- **pre-push**: lint, format-check, typecheck, test, betterleaks, semgrep OWASP

### Conventional commits

All commits must follow conventional commit format. Commitizen enforces this.

- `feat:` → MINOR bump
- `fix:` → PATCH bump
- `feat!:` or `BREAKING CHANGE:` footer → MAJOR bump
- `docs:`, `chore:`, `refactor:`, `test:`, `ci:` → no version bump

**Important**: Do not include `BREAKING CHANGE:` in the commit body unless there
is an actual breaking change. Commitizen parses it literally and will trigger a
MAJOR version bump.

After `cz bump`, push the tag explicitly: `git push origin v<version>` (commitizen
creates lightweight tags, `--follow-tags` only pushes annotated tags).

### Code style

- Line length: 120
- Python 3.13+ typing: `list[str]` not `List[str]`, `X | None` not `Optional[X]`
- Google-style docstrings
- `pathlib.Path` over `os.path`
- `from __future__ import annotations` in all modules

### Testing

- `pytest` with `asyncio_mode = "auto"`
- Tests in `tests/` mirroring `src/` structure
- 145 tests passing
- Graph model and analysis have thorough unit tests

## CI/CD (GitLab)

Pipeline stages: lint → test → build-docs → pages → build → release

- **Release** only triggers on tags matching `^v\d+\.\d+\.\d+$`
- **Pages** deploys mkdocs to GitLab Pages on main branch pushes
- Uses `ghcr.io/astral-sh/uv:0.9-python3.13-bookworm-slim` image

## Configuration reference

All env vars use the `CODEPROBE_` prefix:

| Variable | Default | Notes |
|----------|---------|-------|
| `CODEPROBE_APP_NAME` | `codeprobe` | Application name |
| `CODEPROBE_DEBUG` | `false` | Enable debug logging |
| `CODEPROBE_LOG_LEVEL` | `INFO` | Log level |
| `CODEPROBE_OUTPUT_FORMAT` | `rich` | Output format (`rich`, `json`, `plain`) |

<!-- gitnexus:start -->
# GitNexus — Code Intelligence

This project is indexed by GitNexus as **codeprobe** (2060 symbols, 4158 relationships, 113 execution flows). Use the GitNexus MCP tools to understand code, assess impact, and navigate safely.

> If any GitNexus tool warns the index is stale, run `npx gitnexus analyze` in terminal first.

## Always Do

- **MUST run impact analysis before editing any symbol.** Before modifying a function, class, or method, run `gitnexus_impact({target: "symbolName", direction: "upstream"})` and report the blast radius (direct callers, affected processes, risk level) to the user.
- **MUST run `gitnexus_detect_changes()` before committing** to verify your changes only affect expected symbols and execution flows.
- **MUST warn the user** if impact analysis returns HIGH or CRITICAL risk before proceeding with edits.
- When exploring unfamiliar code, use `gitnexus_query({query: "concept"})` to find execution flows instead of grepping. It returns process-grouped results ranked by relevance.
- When you need full context on a specific symbol — callers, callees, which execution flows it participates in — use `gitnexus_context({name: "symbolName"})`.

## When Debugging

1. `gitnexus_query({query: "<error or symptom>"})` — find execution flows related to the issue
2. `gitnexus_context({name: "<suspect function>"})` — see all callers, callees, and process participation
3. `READ gitnexus://repo/codeprobe/process/{processName}` — trace the full execution flow step by step
4. For regressions: `gitnexus_detect_changes({scope: "compare", base_ref: "main"})` — see what your branch changed

## When Refactoring

- **Renaming**: MUST use `gitnexus_rename({symbol_name: "old", new_name: "new", dry_run: true})` first. Review the preview — graph edits are safe, text_search edits need manual review. Then run with `dry_run: false`.
- **Extracting/Splitting**: MUST run `gitnexus_context({name: "target"})` to see all incoming/outgoing refs, then `gitnexus_impact({target: "target", direction: "upstream"})` to find all external callers before moving code.
- After any refactor: run `gitnexus_detect_changes({scope: "all"})` to verify only expected files changed.

## Never Do

- NEVER edit a function, class, or method without first running `gitnexus_impact` on it.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis.
- NEVER rename symbols with find-and-replace — use `gitnexus_rename` which understands the call graph.
- NEVER commit changes without running `gitnexus_detect_changes()` to check affected scope.

## Tools Quick Reference

| Tool | When to use | Command |
|------|-------------|---------|
| `query` | Find code by concept | `gitnexus_query({query: "auth validation"})` |
| `context` | 360-degree view of one symbol | `gitnexus_context({name: "validateUser"})` |
| `impact` | Blast radius before editing | `gitnexus_impact({target: "X", direction: "upstream"})` |
| `detect_changes` | Pre-commit scope check | `gitnexus_detect_changes({scope: "staged"})` |
| `rename` | Safe multi-file rename | `gitnexus_rename({symbol_name: "old", new_name: "new", dry_run: true})` |
| `cypher` | Custom graph queries | `gitnexus_cypher({query: "MATCH ..."})` |

## Impact Risk Levels

| Depth | Meaning | Action |
|-------|---------|--------|
| d=1 | WILL BREAK — direct callers/importers | MUST update these |
| d=2 | LIKELY AFFECTED — indirect deps | Should test |
| d=3 | MAY NEED TESTING — transitive | Test if critical path |

## Resources

| Resource | Use for |
|----------|---------|
| `gitnexus://repo/codeprobe/context` | Codebase overview, check index freshness |
| `gitnexus://repo/codeprobe/clusters` | All functional areas |
| `gitnexus://repo/codeprobe/processes` | All execution flows |
| `gitnexus://repo/codeprobe/process/{name}` | Step-by-step execution trace |

## Self-Check Before Finishing

Before completing any code modification task, verify:
1. `gitnexus_impact` was run for all modified symbols
2. No HIGH/CRITICAL risk warnings were ignored
3. `gitnexus_detect_changes()` confirms changes match expected scope
4. All d=1 (WILL BREAK) dependents were updated

## Keeping the Index Fresh

After committing code changes, the GitNexus index becomes stale. Re-run analyze to update it:

```bash
npx gitnexus analyze
```

If the index previously included embeddings, preserve them by adding `--embeddings`:

```bash
npx gitnexus analyze --embeddings
```

To check whether embeddings exist, inspect `.gitnexus/meta.json` — the `stats.embeddings` field shows the count (0 means no embeddings). **Running analyze without `--embeddings` will delete any previously generated embeddings.**

> Claude Code users: A PostToolUse hook handles this automatically after `git commit` and `git merge`.

## CLI

| Task | Read this skill file |
|------|---------------------|
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus/gitnexus-exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus/gitnexus-impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus/gitnexus-debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus/gitnexus-refactoring/SKILL.md` |
| Tools, resources, schema reference | `.claude/skills/gitnexus/gitnexus-guide/SKILL.md` |
| Index, status, clean, wiki CLI commands | `.claude/skills/gitnexus/gitnexus-cli/SKILL.md` |

<!-- gitnexus:end -->
