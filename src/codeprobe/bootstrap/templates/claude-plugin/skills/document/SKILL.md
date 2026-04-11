---
name: document
description: "This skill should be used when the user asks to 'document this codebase', 'generate docs', 'create documentation', 'build a documentation directory', 'generate codebase docs', 'document the architecture', 'create docs like ATXDocumentation', or mentions generating a comprehensive documentation suite for a repository."
disable-model-invocation: true
allowed-tools:
  - Bash
  - Read
  - Write
  - Glob
  - Grep
  - Agent
  - mcp__gitnexus__query
  - mcp__gitnexus__context
  - mcp__gitnexus__impact
  - mcp__gitnexus__cypher
  - mcp__gitnexus__tool_map
  - mcp__gitnexus__api_impact
  - mcp__gitnexus__route_map
  - mcp__gitnexus__shape_check
  - mcp__gitnexus__list_repos
  - mcp__plugin_personal-plugins_context7__resolve-library-id
  - mcp__plugin_personal-plugins_context7__query-docs
  - ReadMcpResourceTool
  - ListMcpResourcesTool
  - TaskCreate
  - TaskUpdate
  - TaskList
  - TaskGet
argument-hint: "[output-dir] [--section <name>] [--refresh]"
paths: "**/.codeprobe/**,**/docs/**"
---

# Codebase Documentation Generator

Generate a comprehensive, cross-linked documentation directory for any codebase. Produces 35+ markdown files across 8 subdirectories with Mermaid diagrams, source-level citations, and "See also" cross-references.

## Arguments

Parse `$ARGUMENTS` for:
- **Output directory**: first positional arg (default: `.codeprobe/docs/`)
- **`--section <name>`**: generate only one section (architecture, analysis, reference, behavior, specialized, technical-debt, diagrams, migration)
- **`--refresh`**: re-generate only sections whose source data changed since last run

### Output Directory Placement

The default output is `.codeprobe/docs/` — colocated with all other codeprobe artifacts. This keeps documentation:
- Self-contained alongside index data, SARIF results, and heuristic summaries
- Covered by existing `.gitignore` rules for `.codeprobe/`
- Easy to regenerate (delete `.codeprobe/docs/` and re-run)

To place documentation in a standalone directory (e.g., for committing to version control), pass an explicit path:

```
/document docs/              # → ./docs/
/document documentation/     # → ./documentation/
/document .codeprobe/docs/   # → .codeprobe/docs/ (default)
```

## Progress Tracking

Use TaskCreate and TaskUpdate throughout the pipeline to show the user real-time progress. Create tasks at the start of each phase and mark them completed as agents finish.

At pipeline start, create one task per phase:

```
TaskCreate: "Phase 0 — Pre-flight and data assembly"
TaskCreate: "Phase A — Foundation docs (architecture, analysis, reference)"
TaskCreate: "Phase B — Domain docs (behavior, specialized, technical-debt)"
TaskCreate: "Phase C — Diagrams (6 Mermaid diagram files)"
TaskCreate: "Phase D — Migration + cross-references + README"
```

Mark each task `in_progress` when starting that phase and `completed` when all agents in that phase finish. Within each phase, use the `activeForm` field to show which agent is currently running (e.g., "Generating architecture documentation...").

## Phase 0 — Pre-flight and Shared Data Assembly

### Verify Prerequisites

Read `.codeprobe/heuristic_summary.json`. If missing, run the index first:

```bash
uv run codeprobe index .
```

Wait for completion, then read the generated `heuristic_summary.json`.

### Gather Shared Data

Read all `.codeprobe/` artifacts into working context:

| Artifact | Purpose |
|---|---|
| `heuristic_summary.json` | Volume, languages, frameworks, health, git, complexity, gitnexus metadata |
| `CONTEXT.signatures.md` | Tree-sitter compressed code signatures (API surface) |
| `CONTEXT.orientation.md` | Token-aware directory tree with file sizes |
| `files.all.txt` | Complete file manifest |
| `git_hotspots.json` | Top 30 files by churn |
| `git_cochanges.json` | Co-change pairs for coupling analysis |
| `complexity.json` | Radon cyclomatic complexity per function |
| `semgrep_auto.json` | General SAST findings |
| `semgrep_owasp.json` | OWASP Top Ten findings |
| `typecheck.json` | Type errors (ty or pyright) |
| `lint.json` | Ruff lint violations |
| `dead_code_py.json` | Python dead code (vulture) |
| `dead_code_ts.json` | TypeScript dead code (knip) |
| `deps.json` | Dependency tree |
| `scan.sarif` | Merged SARIF (if scan was run) |

### GitNexus Pre-fetch

If `heuristic_summary.gitnexus.indexed` is true, run three strategic queries and store results for agents:

1. **Communities list**: `mcp__gitnexus__cypher` — `MATCH (c:Community) RETURN c.label, c.symbolCount, c.cohesion ORDER BY c.symbolCount DESC LIMIT 20`
2. **Processes list**: `mcp__gitnexus__cypher` — `MATCH (p:Process) RETURN p.heuristicLabel, p.stepCount ORDER BY p.stepCount DESC LIMIT 20`
3. **Overview**: Read GitNexus resource `gitnexus://repo/{repo_name}/context`

### Create Output Structure

Create the output directory and all subdirectories:

```
<output-dir>/
  architecture/
  behavior/
  analysis/
  diagrams/behavioral/
  diagrams/architecture/
  diagrams/structural/
  reference/
  specialized/
  technical-debt/
  migration/
```

### Refresh Mode

If `--refresh` is set, read `<output-dir>/.docmeta.json`. Compare each section's `generated_at` timestamp against the mtime of its data source artifacts. Skip sections whose sources have not changed. Always re-run Phase D (cross-references may need updating).

### Section Mode

If `--section <name>` is set, run Phase 0 fully, then dispatch only the corresponding agent from Phase A/B/C, then run Phase D.

## Phase A — Foundation Documents (3 agents, sequential)

Dispatch each agent with the shared data payload plus agent-specific inputs. Each agent writes files directly to the output directory.

### 1. doc-architecture agent

**Produces**: `project-overview.md`, `architecture/system-overview.md`, `architecture/components.md`, `architecture/dependencies.md`, `architecture/patterns.md`

**Key inputs**: CONTEXT.signatures.md, CONTEXT.orientation.md, deps.json, gitnexus communities, heuristic_summary

### 2. doc-analysis agent

**Produces**: `analysis/code-metrics.md`, `analysis/complexity-analysis.md`, `analysis/dependency-analysis.md`, `analysis/security-patterns.md`, `technical-debt-report.md`

**Key inputs**: complexity.json, semgrep_auto.json, semgrep_owasp.json, typecheck.json, lint.json, git_hotspots.json, heuristic_summary

### 3. doc-reference agent

**Produces**: `reference/program-structure.md`, `reference/interfaces.md`, `reference/data-models.md`, `reference/api-reference.md`

**Key inputs**: CONTEXT.signatures.md, CONTEXT.orientation.md, files.all.txt

## Phase B — Domain Documents (3 agents, sequential)

### 4. doc-behavior agent

**Produces**: `behavior/business-logic.md`, `behavior/workflows.md`, `behavior/decision-logic.md`, `behavior/error-handling.md`

**Key inputs**: gitnexus processes, CONTEXT.signatures.md. Agent uses `mcp__gitnexus__query` and `Read()` for deep source analysis.

### 5. doc-specialized agent

**Produces**: `specialized/api-documentation.md`, `specialized/database-schemas.md`, `specialized/infrastructure.md`

**Key inputs**: heuristic_summary (for stack detection). Agent uses `Glob`, `Grep`, `Read` to discover and analyze Dockerfiles, terraform, SQL migrations, API definitions.

### 6. doc-technical-debt agent

**Produces**: `technical-debt/summary.md`, `technical-debt/outdated-components.md`, `technical-debt/maintenance-burden.md`, `technical-debt/remediation-plan.md`

**Key inputs**: git_hotspots.json, git_cochanges.json, dead_code_*.json, complexity.json, semgrep findings, lint.json

## Phase C — Diagrams (1 agent)

### 7. doc-diagrams agent

**Produces**: `diagrams/behavioral/sequence-and-activity.md`, `diagrams/behavioral/data-flow.md`, `diagrams/architecture/context-and-security.md`, `diagrams/architecture/integration-patterns.md`, `diagrams/structural/class-diagrams.md`, `diagrams/structural/component-and-deployment.md`

**Key inputs**: gitnexus data, deps.json, CONTEXT.signatures.md, plus paths to all Phase A/B output for cross-referencing. For Mermaid patterns, consult **`references/mermaid-patterns.md`**.

## Phase D — Migration + Assembly (1 agent + inline)

### 8. doc-migration agent

**Produces**: `migration/component-order.md`, `migration/test-specifications.md`, `migration/validation-criteria.md`

**Key inputs**: deps.json, heuristic_summary, architecture output, analysis output

### Cross-Reference Assembly (inline, no agent)

After all agents complete:

1. **Scan** all generated `.md` files — extract H1 title, all backtick-wrapped source file paths
2. **Build co-occurrence index**: `source_file → [documents_referencing_it]` — two documents sharing 2+ source files are cross-linked
3. **Append footers**: For each document, select 3-5 most related documents. Append:
   ```
   ---
   *See also: [Title](relative-path) | [Title](relative-path)*
   ```
4. **Generate README.md**: Navigation hub with section tables, one-line descriptions from each file's H1 + first paragraph, cross-reference index table
5. **Write `.docmeta.json`**: Generation timestamps per section plus data source file paths for refresh mode

For cross-referencing rules and README format, consult **`references/cross-reference-spec.md`**.

## Document Format Rules

All generated documents follow these conventions:

- **H1 title**: Single `#` heading, one per file — this is the document identifier
- **No YAML frontmatter**: H1 serves as the title
- **Source citations**: Reference specific files with LOC — e.g., `` `dispatch.py` (298 LOC) ``
- **Tables**: Use markdown tables for structured data (dependencies, metrics, configs)
- **Mermaid**: All diagrams as Mermaid code blocks in markdown (no image files)
- **Cross-references**: "See also" footer linking 3-5 related documents with relative paths

For structural templates of each output file, consult **`references/document-templates.md`**.

## Tool Selection Guide

Agents have access to codeprobe artifacts, GitNexus MCP tools, context7, and Claude Code native tools. Use the right tool for each job:

| Need | Tool | Why |
|---|---|---|
| Code structure overview | `CONTEXT.signatures.md` | Pre-built, covers entire codebase |
| Specific symbol's callers/callees | `mcp__gitnexus__context` | Graph-powered 360° view |
| Execution flows for a concept | `mcp__gitnexus__query` | Ranked process results |
| Community/cluster structure | `mcp__gitnexus__cypher` | Custom graph queries |
| Blast radius of a component | `mcp__gitnexus__impact` | Upstream/downstream analysis |
| 3rd-party library patterns | context7 `resolve-library-id` → `query-docs` | Current docs for detected frameworks |
| Deep reading of business logic | `Read()` | Source-level detail for behavior docs |
| Finding interface definitions | `Grep` | Pattern search across codebase |
| Discovering config/schema files | `Glob` | File pattern matching |
| Git history/blame | `Bash` (git commands) | Authorship, commit history |
| On-demand code bundle | `Bash` (repomix) | Targeted file bundles |

For the complete data-source-to-document routing table, consult **`references/data-source-map.md`**.

## Reference Files

- **`references/data-source-map.md`** — Which tool/artifact feeds which output document
- **`references/document-templates.md`** — Structural templates for all 35 output files
- **`references/cross-reference-spec.md`** — Cross-linking rules and "See also" generation
- **`references/mermaid-patterns.md`** — Mermaid diagram templates per diagram type
