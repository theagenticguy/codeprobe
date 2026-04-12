# Data Source to Document Routing

A comprehensive mapping of which `.codeprobe/` artifacts, GitNexus MCP tools, context7, and Claude Code native tools feed which output documents. Each agent should consult this file to know exactly which data source to read for each document it produces.

---

## Primary Artifacts (from `codeprobe index`)

### 1. `heuristic_summary.json`

Pre-computed metrics covering volume, languages, frameworks, health, git, complexity, and GitNexus metadata.

| Output Document | What to Extract |
|---|---|
| `project-overview.md` | `volume` (repo size, language breakdown), `health` (summary health grade), `gitnexus` (community/process counts for scale context), `volume.frameworks` (framework names for description) |
| `analysis/code-metrics.md` | `health` (all sub-fields: lint violations, type errors, semgrep findings), `complexity` (avg cyclomatic complexity, top complex functions), `git` (total commits, active contributors) |
| `technical-debt/summary.md` | `health` (dead code count, lint violations, type errors), `complexity` (bus factor risks, top complex functions), `git.most_coupled_pairs` |

### 2. `CONTEXT.signatures.md`

Tree-sitter compressed code signatures covering the entire API surface: classes, functions, methods, type hints, decorators.

| Output Document | What to Extract |
|---|---|
| `architecture/components.md` | Top-level classes and modules, class hierarchies, decorator patterns (e.g., `@dataclass`, `@router`) |
| `reference/interfaces.md` | Protocol classes, abstract base classes, TypeScript interfaces, exported type aliases |
| `reference/data-models.md` | Pydantic models, dataclasses, TypedDicts, enums, database model classes |
| `reference/api-reference.md` | Public function signatures, route handler signatures, exported constants |

### 3. `CONTEXT.orientation.md`

Token-aware directory tree with file sizes and directory summaries.

| Output Document | What to Extract |
|---|---|
| `reference/program-structure.md` | Full directory tree, directory purpose annotations, file size distribution |
| `project-overview.md` | Top-level directory layout for the "Repository Structure" section |

### 4. `git_hotspots.json`

Top 30 files by commit frequency (churn).

| Output Document | What to Extract |
|---|---|
| `technical-debt/maintenance-burden.md` | Full hotspot list ranked by churn, percentage of total commits per file |
| `analysis/code-metrics.md` | Churn distribution for the "Development Activity" section |

### 5. `git_cochanges.json`

File pairs that frequently change together in the same commit.

| Output Document | What to Extract |
|---|---|
| `architecture/dependencies.md` | Implicit coupling pairs (files not linked by import but always changed together) |
| `technical-debt/maintenance-burden.md` | Coupling clusters indicating hidden dependencies or shotgun surgery patterns |

### 6. `complexity.json`

Radon cyclomatic complexity per function/method.

| Output Document | What to Extract |
|---|---|
| `analysis/complexity-analysis.md` | Full complexity table: function name, file, line range, complexity score, grade |
| `technical-debt/summary.md` | Count of functions above threshold (C grade or worse), worst offenders |

### 7. `semgrep_auto.json`

General SAST findings from Semgrep auto-config rules.

| Output Document | What to Extract |
|---|---|
| `analysis/security-patterns.md` | Finding categories, rule IDs, severity distribution, affected files |
| `technical-debt/summary.md` | Count by severity, top recurring rules |

### 8. `semgrep_owasp.json`

OWASP Top Ten findings from Semgrep OWASP rule pack.

| Output Document | What to Extract |
|---|---|
| `analysis/security-patterns.md` | Findings mapped to OWASP categories (injection, auth, XSS, etc.), severity, affected files |

### 9. `typecheck.json`

Type errors from ty (or pyright/tsc).

| Output Document | What to Extract |
|---|---|
| `analysis/code-metrics.md` | Total type error count, error distribution by file, most common error types |
| `technical-debt/summary.md` | Type error count as a debt indicator |

### 10. `lint.json`

Ruff lint violations.

| Output Document | What to Extract |
|---|---|
| `analysis/code-metrics.md` | Violation count by category (import, style, complexity, convention), top rules |

### 11. `dead_code_py.json` / `dead_code_ts.json`

Dead code detected by vulture (Python) and knip (TypeScript).

| Output Document | What to Extract |
|---|---|
| `technical-debt/outdated-components.md` | Unused functions, classes, imports, variables with file locations and confidence scores |

### 12. `deps.json`

Dependency tree (pip/npm).

| Output Document | What to Extract |
|---|---|
| `architecture/dependencies.md` | Direct vs. transitive dependency counts, dependency tree depth, key dependencies |
| `analysis/dependency-analysis.md` | Full dependency tree, version constraints, potential conflicts, outdated packages |

### 13. `files.all.txt`

Complete file manifest (every tracked file in the repo).

| Output Document | What to Extract |
|---|---|
| `reference/program-structure.md` | Full file listing for cross-referencing with orientation tree |

### 14. `scan.sarif` (if available)

Merged SARIF v2.1.0 file from `codeprobe scan`. Contains one run per scanner with full finding details.

| Output Document | What to Extract |
|---|---|
| `analysis/security-patterns.md` | All scanner results with rule metadata, locations, severity levels |
| `technical-debt/summary.md` | Aggregate finding counts across all scanners |

---

## GitNexus MCP Tools

Use these when you need structural intelligence beyond what static artifacts provide. GitNexus queries are on-demand -- call them when a document needs graph-derived insight.

| Tool | Documents Fed | What to Query | When to Use |
|---|---|---|---|
| `mcp__gitnexus__query` | `behavior/workflows.md`, `behavior/business-logic.md`, `diagrams/behavioral/` | Query with concepts like "authentication flow", "request handling", "error recovery" | To discover execution flows for behavioral documentation. Query once per major concept area. |
| `mcp__gitnexus__context` | `architecture/components.md`, `behavior/decision-logic.md` | Query with symbol names of key classes/functions identified from signatures | To get 360-degree view of a symbol: callers, callees, community membership, process participation |
| `mcp__gitnexus__impact` | `technical-debt/maintenance-burden.md`, `migration/component-order.md` | Query with high-churn or high-complexity function names, `direction: "upstream"` | To determine blast radius of debt hotspots, and to order components by dependency depth for migration |
| `mcp__gitnexus__cypher` | `architecture/system-overview.md`, `architecture/patterns.md`, `diagrams/architecture/`, `analysis/dependency-analysis.md` | Community structure: `MATCH (c:Community) RETURN c.label, c.symbolCount, c.cohesion`; Cross-community edges: `MATCH (a)-[r]->(b) WHERE a.community <> b.community RETURN ...` | To extract architectural boundaries, inter-module coupling, and community-level metrics for diagrams |
| `mcp__gitnexus__tool_map` | `specialized/api-documentation.md` | Call with no arguments to get full tool/endpoint inventory | When the codebase exposes tools, CLI commands, or registered handlers |
| `mcp__gitnexus__api_impact` | `specialized/api-documentation.md`, `migration/validation-criteria.md` | Query with API endpoint or route name | To trace which internal functions back an API endpoint and what changes would break it |
| `mcp__gitnexus__route_map` | `specialized/api-documentation.md` | Call with no arguments to get full route inventory | When the codebase has HTTP routes, CLI subcommands, or event handlers to catalog |

---

## context7 MCP Tools

Use context7 to look up current documentation for frameworks and libraries detected in the project. This fills in the "how the project uses framework X" sections with accurate, version-specific information.

**Workflow**: `resolve-library-id` first (get the library ID), then `query-docs` with targeted queries.

| Trigger | Query Strategy | Documents Fed |
|---|---|---|
| `heuristic_summary.volume.frameworks` lists a web framework (FastAPI, Django, Express, etc.) | Resolve the framework, then query for routing patterns, middleware, dependency injection | `project-overview.md` (framework description), `architecture/patterns.md` (framework-specific patterns) |
| `heuristic_summary.volume.frameworks` lists an API framework | Resolve the framework, then query for endpoint definition, serialization, auth patterns | `specialized/api-documentation.md` (API framework conventions) |
| `deps.json` shows ORM or database library (SQLAlchemy, Prisma, TypeORM) | Resolve the library, then query for model definition, migration, query patterns | `specialized/database-schemas.md` (ORM conventions), `reference/data-models.md` (model patterns) |
| `deps.json` shows infrastructure SDK (boto3, @aws-sdk, terraform CDK) | Resolve the library, then query for service client patterns, configuration | `specialized/infrastructure.md` (cloud SDK usage patterns) |

---

## Claude Code Native Tools

These are the fallback for information not captured in pre-built artifacts. Use them for deep source reading, pattern discovery, and git history analysis.

| Tool | Documents Fed | What to Search For |
|---|---|---|
| `Read()` | `behavior/business-logic.md`, `behavior/decision-logic.md`, `behavior/error-handling.md` | Read source files identified by GitNexus queries or signatures. Focus on: conditional logic, error handling blocks, business rule implementations, configuration parsing. Read 50-100 lines of context around key functions. |
| `Grep` | `reference/interfaces.md`, `reference/data-models.md`, `specialized/api-documentation.md`, `specialized/database-schemas.md` | **Interfaces**: `class.*Protocol`, `class.*ABC`, `@abstractmethod`, `interface `, `type.*=`. **Data models**: `class.*BaseModel`, `@dataclass`, `class.*Enum`, `class.*TypedDict`, `CREATE TABLE`, `db.Model`. **API endpoints**: `@app.route`, `@router.`, `@api_view`, `app.get(`, `app.post(`. **DB schemas**: `alembic`, `migration`, `CREATE INDEX`, `ALTER TABLE`. |
| `Glob` | `specialized/infrastructure.md`, `specialized/database-schemas.md`, `migration/component-order.md` | **Infrastructure**: `**/Dockerfile*`, `**/*.tf`, `**/docker-compose*.yml`, `**/.github/workflows/*.yml`, `**/.gitlab-ci.yml`, `**/Jenkinsfile`. **DB schemas**: `**/migrations/**`, `**/alembic/**`, `**/*.sql`. **Migration ordering**: `**/test_*.py`, `**/*_test.py`, `**/*.test.ts`, `**/*.spec.ts`, `**/*.toml`, `**/*.yaml`, `**/*.json` (config files). |
| `Bash` (git) | `technical-debt/maintenance-burden.md`, `migration/validation-criteria.md` | **Maintenance**: `git log --format='%aN' -- <file>` (authorship per file), `git log --oneline --since='6 months ago' -- <file>` (recent activity), `git blame --line-porcelain <file>` (line-level authorship). **Validation**: `git log --oneline -20` (recent commit quality), test file counts, CI config presence. |
| `Bash` (repomix) | Any document needing deep directory analysis | `repomix --include '<dir>/**' --compress --output /tmp/bundle.md` to get a compressed view of a specific directory. Use when an agent needs to analyze a subsystem in depth beyond what signatures provide. |

---

## Agent-to-Data-Source Matrix

Each agent reads a subset of pre-fetched artifacts and makes on-demand queries. This grid shows the full mapping.

| Agent | Pre-fetched Artifacts | GitNexus Queries | Native Tools |
|---|---|---|---|
| **doc-architecture** | heuristic_summary.json, CONTEXT.signatures.md, CONTEXT.orientation.md, deps.json, git_cochanges.json (for implicit coupling in dependencies.md) | `cypher` (communities, cross-community edges), `context` (key symbols) | context7 (framework docs) |
| **doc-analysis** | heuristic_summary.json, complexity.json, semgrep_auto.json, semgrep_owasp.json, typecheck.json, lint.json, git_hotspots.json, scan.sarif | -- | -- |
| **doc-reference** | CONTEXT.signatures.md, CONTEXT.orientation.md, files.all.txt | -- | `Grep` (interfaces, data models, API endpoints), context7 (ORM/framework patterns) |
| **doc-behavior** | CONTEXT.signatures.md | `query` (execution flows by concept), `context` (symbol neighborhoods) | `Read()` (deep source reading for business logic, decision trees, error handling) |
| **doc-specialized** | heuristic_summary.json, deps.json | `tool_map`, `api_impact`, `route_map` | `Glob` (Dockerfiles, terraform, SQL migrations, CI configs), `Grep` (route decorators, schema definitions), `Read()` (config files), context7 (framework/SDK docs) |
| **doc-technical-debt** | heuristic_summary.json, git_hotspots.json, git_cochanges.json, dead_code_py.json, dead_code_ts.json, complexity.json, semgrep_auto.json, lint.json, scan.sarif | `impact` (blast radius of debt hotspots) | `Bash` (git log/blame for authorship, bus factor) |
| **doc-diagrams** | CONTEXT.signatures.md, deps.json, all Phase A/B output | `cypher` (community structure, cross-module edges), `query` (execution flows for sequence diagrams) | -- |
| **doc-migration** | heuristic_summary.json, deps.json, architecture output, analysis output | `impact` (dependency depth for component ordering) | `Glob` (test files, config files), `Bash` (git log for CI status, test coverage) |