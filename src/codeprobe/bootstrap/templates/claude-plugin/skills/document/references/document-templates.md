# Document Templates — All 35 Output Files

Structural templates for every file the documentation generator produces. Each template specifies the H1 title, expected sections, data sources, table formats, and inclusion/exclusion notes.

Agents MUST follow these templates to ensure consistency across the documentation suite. Conventions:

- **H1 title** = document identifier (no YAML frontmatter)
- **Source citations** with LOC: `` `dispatch.py` (298 LOC) ``
- **Bold** package names on first mention: **bonk-memory**
- **Tables** for structured data — use the exact column headers shown
- **Mermaid** code blocks for all diagrams (no image files)
- **"See also" footer**: `---\n*See also: [Title](path) | [Title](path)*`

---

## Root Files (3)

---

### README.md

```
# {Project Name} — Documentation
```

**H2 Sections**:

#### H2 Overview

2-3 sentences: what the project is, primary language/framework, scale (LOC, packages).

**Source**: `heuristic_summary.json` (volume, languages), `CONTEXT.orientation.md` (first paragraph).

#### H2 Quick Navigation

| Section | Description |
|---|---|
| [Architecture](architecture/) | System design, components, dependencies, patterns |
| [Behavior](behavior/) | Business logic, workflows, decision trees, error handling |
| [Analysis](analysis/) | Code metrics, complexity, security, dependencies |
| [Diagrams](diagrams/) | Mermaid diagrams: sequence, data flow, class, deployment |
| [Reference](reference/) | File tree, interfaces, data models, API surface |
| [Specialized](specialized/) | API docs, database schemas, infrastructure |
| [Technical Debt](technical-debt/) | Findings, outdated components, remediation plan |
| [Migration](migration/) | Component order, test specs, validation criteria |

Each row links to the subdirectory. Description is a fixed string (not generated per-repo).

#### H2 Architecture (pipe-separated links to all architecture/ files)

Format: `[System Overview](architecture/system-overview.md) | [Components](architecture/components.md) | ...`

Repeat this pattern for every subdirectory — one H2 per subdirectory with pipe-separated links and a one-sentence summary per file pulled from the file's first paragraph.

#### H2 Cross-Reference Index

| Topic | Primary Document | Related |
|---|---|---|
| Authentication | [Business Logic](behavior/business-logic.md) | [Security Patterns](analysis/security-patterns.md), [Workflows](behavior/workflows.md) |
| Database | [Database Schemas](specialized/database-schemas.md) | [Data Models](reference/data-models.md), [Dependencies](architecture/dependencies.md) |

**Source**: Cross-reference assembly (Phase D) — built from co-occurrence of source file citations across documents.

**Notes**: Every topic row must link to at least one primary and one related document. Topics are derived from the gitnexus community labels or from frequently co-cited source files.

---

### project-overview.md

```
# Project Overview — {Project Name}
```

#### H2 Technology Stack

| Category | Technology | Version | Notes |
|---|---|---|---|
| Language | Python | 3.13 | Primary language |
| Framework | FastAPI | 0.115 | HTTP API layer |
| Database | PostgreSQL | 16 | Primary datastore |
| ORM | SQLAlchemy | 2.0 | Async sessions |
| Task Queue | Celery | 5.4 | Background processing |

**Source**: `heuristic_summary.json` (languages, frameworks, detected_stack). Use context7 `resolve-library-id` + `query-docs` to get current stable versions and one-line descriptions for each detected framework.

**Notes**: Include ALL detected technologies — languages, frameworks, databases, ORMs, task queues, caching layers, message brokers, CI tools. The "Notes" column gives a one-line purpose within this project (not a generic description).

#### H2 Repository Layout

Prose description of the top-level directory structure. For each package or major directory, include:

- **{package-name}/** — one-line purpose. `{N}` files, `{LOC}` lines.

Nest sub-packages with indentation. Show only directories that contain source code, tests, or configuration — skip `.git/`, `node_modules/`, `__pycache__/`.

**Source**: `CONTEXT.orientation.md` (directory tree), `heuristic_summary.json` (volume breakdown).

#### H2 Codebase Metrics

A single summary line:

> ~{total_loc} lines of code | {N} packages | {N} migration files | {coverage}% test coverage

Then a compact table:

| Metric | Value |
|---|---|
| Total LOC (source) | 45,200 |
| Total files | 312 |
| Test files | 87 |
| Test coverage | 82% |
| Open type errors | 14 |
| Lint violations | 38 |
| SAST findings | 5 |

**Source**: `heuristic_summary.json` (volume), `typecheck.json` (error count), `lint.json` (violation count), `semgrep_auto.json` (finding count).

**Notes**: Only include metrics that have non-zero values. If test coverage data is unavailable, omit that row rather than guessing.

---

### technical-debt-report.md

```
# Technical Debt Report — {Project Name}
```

This is the root-level executive summary. Detailed findings live in `technical-debt/`.

#### H2 Executive Summary

| Severity | Count | Examples |
|---|---|---|
| Critical | 2 | SQL injection in `handler.py`, hardcoded secret in `config.py` |
| High | 8 | 3 god functions (>40 CC), 5 type errors in public API |
| Medium | 23 | Dead code (15 functions), lint violations (8 rules) |
| Low | 12 | Naming conventions, import ordering |

**Source**: Aggregate from `semgrep_auto.json`, `semgrep_owasp.json`, `complexity.json`, `dead_code_py.json`, `dead_code_ts.json`, `typecheck.json`, `lint.json`.

#### H2 Key Findings

Numbered list of the top 5 most impactful findings. Each entry:

1. **{One-line title}** — `{file}:{line}` ({scanner}). {2-3 sentence explanation of impact.}

Order by: security > correctness > complexity > dead code > style.

**Source**: Same as Executive Summary, prioritized by severity and blast radius (use `git_hotspots.json` to weight findings in high-churn files higher).

#### H2 Recommendations

Numbered prioritized action items:

1. **{Action verb} {target}** — {why, referencing the finding above}. Estimated scope: {N files, N functions}.
2. ...

**Source**: Derived from Key Findings. Each recommendation must cite the finding it addresses.

**Notes**: Limit to 10 recommendations. Do not include style/formatting issues — those belong in the detailed `technical-debt/summary.md`.

---

## architecture/ (4 files)

---

### architecture/system-overview.md

```
# System Overview
```

#### H2 High-Level Architecture

3-5 paragraphs of prose describing:
- What the system does (purpose, domain)
- How it is structured (monolith, microservices, monorepo, CLI tool, library)
- Key architectural decisions and their rationale

**Source**: `CONTEXT.orientation.md` (first section), gitnexus `context` resource, `heuristic_summary.json` (project type).

#### H2 System Layers

H3 per architectural layer (e.g., Presentation, API, Service, Domain, Data, Infrastructure). Each H3:

- **Responsibilities**: 2-3 bullet points
- **Key files**:
  - `{file}` ({LOC} LOC) — {one-line purpose}
  - `{file}` ({LOC} LOC) — {one-line purpose}

**Source**: gitnexus communities (map communities to layers), `CONTEXT.signatures.md` (file purposes), `CONTEXT.orientation.md` (LOC).

**Notes**: If the codebase does not have clear layers (e.g., a flat script collection), use functional groupings instead (e.g., "Entry Points", "Core Logic", "Utilities", "Configuration").

#### H2 External Services

| Service | Purpose | Connection Method | Config Location |
|---|---|---|---|
| PostgreSQL | Primary datastore | asyncpg via SQLAlchemy | `config.py:DATABASE_URL` |
| Redis | Cache + session store | redis-py | `config.py:REDIS_URL` |
| AWS S3 | File storage | boto3 | `config.py:S3_BUCKET` |

**Source**: `Grep` for connection strings, URL patterns, client instantiations. `deps.json` for database/service client libraries. `heuristic_summary.json` for detected services.

**Notes**: Include only services the code connects to — not theoretical integrations. Each must cite the config location where the connection is configured.

#### H2 Deployment

Prose description of:
- How to run in development (commands, env vars)
- How to run in production (Docker, Kubernetes, serverless)
- Key environment variables

**Source**: `Glob` for `Dockerfile`, `docker-compose.yml`, `Procfile`, `serverless.yml`. `Grep` for `ENV` and env var references. `heuristic_summary.json` (detected IaC).

---

### architecture/components.md

```
# Component Catalog
```

H2 per package or top-level module. H3 per component within that package.

#### H2 {package-name}

Brief description of the package's role (1-2 sentences).

##### H3 {component-name}

- **Purpose**: One sentence
- **Key files**:
  - `{file}` ({LOC} LOC) — {description}
- **Responsibilities**: Bulleted list (3-5 items)
- **Public interface**: Key functions/classes with signatures (from CONTEXT.signatures.md)

**Source**: `CONTEXT.signatures.md` (file-level signatures), gitnexus `context` per component (callers/callees), `CONTEXT.orientation.md` (LOC).

**Notes**: Group related files into components — do not list every file as its own component. A component is a cohesive unit (e.g., "Authentication", "Task Scheduler", "Report Generator"). Aim for 5-15 components total depending on codebase size.

---

### architecture/dependencies.md

```
# Dependency Analysis
```

#### H2 Internal Dependencies

Narrative describing how packages/modules depend on each other. Include a Mermaid flowchart:

````markdown
```mermaid
graph LR
    A[api] --> B[services]
    B --> C[domain]
    B --> D[data]
    C --> E[models]
    D --> E
```
````

Then a table of the most-imported modules:

| Module | Imported By | Import Count |
|---|---|---|
| `models/base.py` | 24 modules | 24 |
| `config.py` | 18 modules | 18 |
| `utils/logging.py` | 15 modules | 15 |

**Source**: `deps.json` (internal dependency tree), gitnexus `cypher` (`MATCH (a)-[:CALLS|IMPORTS]->(b) RETURN ...`).

#### H2 External Dependencies

Per-package table:

| Package | Version | Purpose | License |
|---|---|---|---|
| fastapi | ^0.115.0 | HTTP framework | MIT |
| sqlalchemy | ^2.0.0 | ORM | MIT |
| pydantic | ^2.10.0 | Data validation | MIT |

**Source**: `deps.json` (external dependencies with versions). Use context7 for purpose descriptions if available.

**Notes**: Separate tables per package.json / pyproject.toml if multi-package repo. Include the version constraint as declared (not resolved).

#### H2 Coupling Analysis

| File A | File B | Co-change Count | Coupling Type |
|---|---|---|---|
| `api/routes.py` | `services/user.py` | 28 | Logical (always changed together) |
| `models/user.py` | `migrations/003.py` | 15 | Structural (schema ↔ migration) |

**Source**: `git_cochanges.json` (top co-change pairs). Coupling type is inferred: structural (import relationship exists in deps.json) vs. logical (no import, but always changed together).

---

### architecture/patterns.md

```
# Architectural Patterns
```

#### H2 Architectural Patterns

Numbered list. Each entry:

**{N}. {Pattern Name}**

- **Description**: What the pattern is and why it's used here
- **Where used**: List of files/modules (with LOC)
- **Example**: Brief code reference or pseudocode showing the pattern in action

Typical patterns to look for:
- Repository pattern, Service layer, Factory, Strategy, Observer, Middleware, Decorator, Command/CQRS, Event-driven, Plugin architecture

**Source**: gitnexus communities (cluster labels suggest patterns), `CONTEXT.signatures.md` (class hierarchies, decorator usage), `Grep` for `@app.middleware`, `AbstractBase`, `Protocol`, factory functions.

#### H2 Anti-Patterns

Bulleted list of identified issues:

- **{Anti-pattern name}** — Found in `{file}` ({LOC} LOC). {Description of the issue and why it's problematic.}

Typical anti-patterns: god objects, circular imports, shotgun surgery (high co-change count), feature envy, dead code accumulation.

**Source**: `complexity.json` (god functions), `git_cochanges.json` (shotgun surgery), `dead_code_py.json` / `dead_code_ts.json`, gitnexus communities (oversized communities).

**Notes**: Only include anti-patterns with concrete evidence from the analysis data. Do not speculate.

---

## behavior/ (4 files)

---

### behavior/business-logic.md

```
# Business Logic
```

> **Note**: This document describes behavioral rules extracted from source code analysis. Rules may have additional context in external documentation not captured here.

H2 per domain area (discovered via gitnexus communities and process labels).

#### H2 {Domain Area} (e.g., Queue Management, Scoring, Trust, Billing)

For each area:

- **Overview**: 2-3 sentences describing what this domain area does
- **Key rules**:
  - {Rule description} — `{file}:{line}` — {threshold/formula if applicable}
  - {Rule description} — `{file}:{line}`
- **Constants and thresholds**:
  | Name | Value | Location | Purpose |
  |---|---|---|---|
  | `MAX_RETRY_COUNT` | 3 | `config.py:42` | Maximum task retry attempts |
  | `SCORE_THRESHOLD` | 0.75 | `scoring.py:18` | Minimum passing score |

**Source**: gitnexus `query` for domain concepts → find relevant processes and symbols. `Read()` for deep source analysis of business rule implementations. `Grep` for constants and threshold definitions.

**Notes**: Focus on rules that have business significance — not implementation details like "uses a for loop". Include formulas verbatim when found (e.g., `score = (weight * raw_value) / max_value`). Cite the exact source file and line.

---

### behavior/workflows.md

```
# Workflows
```

H2 per workflow. Each workflow is a numbered step-by-step sequence.

#### H2 {Workflow Name} (e.g., User Registration, Order Processing)

**Trigger**: What initiates this workflow (HTTP request, scheduled job, queue message, CLI command).

**Steps**:

1. **{Step name}** — `{function_name}()` in `{file}` ({LOC} LOC)
   - {What happens in this step}
   - {Key decision points or branches}

2. **{Step name}** — `{function_name}()` in `{file}` ({LOC} LOC)
   - {What happens}

**Outcome**: What the workflow produces (database record, API response, file output, side effect).

**Error paths**: What happens when step N fails (retry, fallback, abort).

**Source**: gitnexus processes (each process maps to a workflow). `mcp__gitnexus__query` to discover processes, then `Read()` on each step's source file for details.

**Notes**: Order workflows by importance (user-facing first, background jobs last). Include at most 10-12 workflows — if more exist, prioritize by gitnexus step count and process relevance.

---

### behavior/decision-logic.md

```
# Decision Logic
```

H2 per decision tree or branching logic block.

#### H2 {Decision Name} (e.g., Rate Limiting, Access Control, Retry Strategy)

Prose description of the decision, then structured if/else representation:

```
IF {condition_1}
  → {outcome_1} ({file}:{line})
ELIF {condition_2}
  → {outcome_2} ({file}:{line})
ELSE
  → {default_outcome} ({file}:{line})
```

Or as a decision table:

| Condition | Value/Range | Outcome | Source |
|---|---|---|---|
| User role | admin | Full access | `auth.py:45` |
| User role | member | Read-only | `auth.py:48` |
| User role | guest | Denied | `auth.py:51` |

**Source**: gitnexus `context` for branching symbols (functions with high cyclomatic complexity), `Read()` for conditional logic extraction.

**Notes**: Focus on decisions with business impact — authorization, scoring, routing, retry, throttling. Skip trivial conditionals (null checks, type guards). Each decision must cite the exact source location.

---

### behavior/error-handling.md

```
# Error Handling Patterns
```

#### H2 Retry Strategies

For each retry pattern found:

- **Where**: `{file}` ({LOC} LOC)
- **Mechanism**: {exponential backoff, fixed delay, immediate retry}
- **Max attempts**: {N}
- **Backoff**: {formula or fixed delay}
- **On exhaustion**: {raise, fallback, dead letter}

**Source**: `Grep` for retry patterns (`@retry`, `tenacity`, `backoff`, `max_retries`, `retry_count`), `Read()` for configuration details.

#### H2 Circuit Breakers

Same format as retry strategies — where, threshold, half-open behavior, fallback.

**Source**: `Grep` for circuit breaker patterns (`CircuitBreaker`, `circuit_breaker`, `half_open`).

#### H2 Graceful Degradation

Describe fallback behaviors when services are unavailable:

- **{Service}** unavailable → {fallback behavior} — `{file}:{line}`

**Source**: `Grep` for fallback patterns, `try/except` blocks around external service calls.

#### H2 Crash Recovery

- Startup recovery procedures
- State persistence for resumption
- Idempotency guarantees

**Source**: `Grep` for `on_startup`, `signal.signal`, checkpoint/resume patterns.

**Notes**: Include only patterns that actually exist in the codebase. If no circuit breakers are found, omit that H2 entirely rather than writing "None found." Each pattern must cite at least one source file.

---

## analysis/ (4 files)

---

### analysis/code-metrics.md

```
# Code Metrics
```

#### H2 Lines of Code

| Package | Files | LOC | % of Total |
|---|---|---|---|
| src/api/ | 24 | 8,400 | 18.6% |
| src/services/ | 18 | 12,300 | 27.2% |
| src/models/ | 12 | 3,200 | 7.1% |
| tests/ | 45 | 9,800 | 21.7% |
| **Total** | **142** | **45,200** | **100%** |

**Source**: `heuristic_summary.json` (volume breakdown by directory).

#### H2 Largest Files

| Rank | File | LOC | Primary Purpose |
|---|---|---|---|
| 1 | `src/services/dispatch.py` | 892 | Job dispatch orchestration |
| 2 | `src/api/handlers.py` | 654 | HTTP request handlers |
| 3 | `src/models/schema.py` | 521 | Database schema definitions |

**Source**: `heuristic_summary.json` or `CONTEXT.orientation.md` (file sizes). Top 15 files.

#### H2 Type Errors

Total: **{N}** type errors across **{M}** files.

| File | Error Count | Top Error Type |
|---|---|---|
| `src/services/auth.py` | 5 | Missing return type |
| `src/api/routes.py` | 3 | Incompatible argument |

**Source**: `typecheck.json`. Show top 10 files by error count.

**Notes**: If no type checker was run (typecheck.json missing), state "Type checking was not run for this codebase" and omit the table.

#### H2 Lint Violations

Total: **{N}** violations across **{M}** rules.

| Rule | Count | Category | Description |
|---|---|---|---|
| E501 | 42 | formatting | Line too long |
| F841 | 8 | correctness | Local variable assigned but never used |
| B006 | 3 | correctness | Mutable default argument |

**Source**: `lint.json`. Aggregate by rule, sort by count descending. Top 15 rules.

#### H2 Churn Hotspots

| Rank | File | Commits (90d) | Findings | Risk |
|---|---|---|---|---|
| 1 | `src/services/dispatch.py` | 45 | 12 | High |
| 2 | `src/api/handlers.py` | 38 | 8 | High |

**Source**: `git_hotspots.json`. Cross-reference with finding counts from lint/typecheck/semgrep. Risk = High if both churn rank ≤ 10 and finding count ≥ 5.

---

### analysis/complexity-analysis.md

```
# Complexity Analysis
```

#### H2 Top Complex Functions

| Rank | Function | File | Lines | Cyclomatic Complexity |
|---|---|---|---|---|
| 1 | `dispatch_task()` | `src/services/dispatch.py` | 145 | 42 |
| 2 | `process_payment()` | `src/billing/processor.py` | 98 | 28 |
| 3 | `validate_input()` | `src/api/validation.py` | 67 | 22 |

**Source**: `complexity.json` (radon output). Top 20 functions sorted by cyclomatic complexity descending.

**Notes**: Include the CC threshold context — CC ≤ 10 is simple, 11-20 is moderate, 21-50 is complex, >50 is untestable. Flag any function with CC > 20.

#### H2 God Files

Files with the highest concentration of complexity (sum of CC across all functions in the file):

| File | Functions | Total CC | Avg CC | Max CC |
|---|---|---|---|---|
| `src/services/dispatch.py` | 12 | 128 | 10.7 | 42 |
| `src/billing/processor.py` | 8 | 89 | 11.1 | 28 |

**Source**: Aggregate `complexity.json` by file.

#### H2 Tight Coupling

| File A | File B | Co-change Count | Recommendation |
|---|---|---|---|
| `routes.py` | `handlers.py` | 34 | Consider merging or introducing shared interface |
| `models/user.py` | `services/user.py` | 28 | Expected coupling (model ↔ service) |

**Source**: `git_cochanges.json`. Top 15 pairs. Add "Recommendation" column: expected coupling (model↔migration, route↔handler) vs. unexpected (unrelated modules changing together).

---

### analysis/dependency-analysis.md

```
# Dependency Analysis
```

#### H2 Internal Dependency Map

Narrative description of the import graph. Which modules are hubs (most imported), which are leaves (import but are not imported).

| Module | Inbound Imports | Outbound Imports | Role |
|---|---|---|---|
| `models/base.py` | 24 | 2 | Hub (foundation) |
| `utils/logging.py` | 18 | 1 | Hub (cross-cutting) |
| `api/routes.py` | 0 | 12 | Leaf (entry point) |

**Source**: `deps.json`, gitnexus `cypher` for import relationships.

#### H2 Critical Paths

Modules where a breaking change would cascade farthest:

| Module | Downstream Dependents | Risk Level |
|---|---|---|
| `models/base.py` | 24 (all model files) | Critical |
| `config.py` | 18 (all services) | Critical |

**Source**: gitnexus `impact` with `direction: "upstream"` on the top hub modules.

#### H2 Coupling Metrics

| Metric | Value | Assessment |
|---|---|---|
| Avg module fan-in | 4.2 | Normal |
| Max module fan-in | 24 | High — `models/base.py` |
| Circular dependencies | 0 | Clean |
| Avg co-change coupling | 3.1 | Low |

**Source**: Computed from `deps.json` and `git_cochanges.json`.

---

### analysis/security-patterns.md

```
# Security Analysis
```

#### H2 SAST Findings

| ID | Rule | Severity | File | Line | Description |
|---|---|---|---|---|---|
| 1 | python.lang.security.sql-injection | error | `handler.py` | 42 | User input in SQL string |
| 2 | python.lang.security.insecure-hash | warning | `auth.py` | 88 | MD5 used for password |

**Source**: `semgrep_auto.json` (general SAST findings). All findings, sorted by severity then file.

#### H2 OWASP Top Ten Coverage

| OWASP Category | Finding Count | Status |
|---|---|---|
| A01 Broken Access Control | 0 | Pass |
| A02 Cryptographic Failures | 1 | Warning |
| A03 Injection | 2 | Fail |
| A04-A10 ... | ... | ... |

**Source**: `semgrep_owasp.json`. Map each finding's rule ID to its OWASP category.

**Notes**: List all 10 OWASP categories even if count is 0. Mark as "Pass" (0 findings), "Warning" (warnings only), or "Fail" (error-level findings).

#### H2 Credentials and Secrets

| Finding | File | Line | Status |
|---|---|---|---|
| AWS access key pattern | `.env.example` | 3 | False positive (placeholder) |
| Hardcoded JWT secret | `config.py` | 15 | True positive |

**Source**: `scan.sarif` (betterleaks scanner results). If no betterleaks findings, state "No credential leaks detected by betterleaks scanner."

#### H2 Dependency Vulnerabilities

| Package | Version | CVE | Severity | Fix Version |
|---|---|---|---|---|
| requests | 2.28.0 | CVE-2023-32681 | Medium | 2.31.0 |

**Source**: `scan.sarif` (osv-scanner, pip-audit, npm-audit, grype results).

**Notes**: If no vulnerability scanners were run, state that explicitly. Do not omit the section silently.

---

## diagrams/ (6 files)

All diagram files follow the same meta-template: minimal prose (section headings and one-line descriptions only), with Mermaid code blocks as the primary content.

---

### diagrams/behavioral/sequence-and-activity.md

```
# Sequence & Activity Diagrams
```

H2 per workflow. Each H2 contains a Mermaid `sequenceDiagram` or `flowchart` block.

#### H2 {Workflow Name}

One-line description of what the workflow does.

````markdown
```mermaid
sequenceDiagram
    actor User
    participant API as API Gateway
    participant Auth as Auth Service
    participant DB as Database

    User->>API: POST /login
    API->>Auth: validate_credentials()
    Auth->>DB: SELECT user WHERE email = ?
    DB-->>Auth: user record
    Auth-->>API: JWT token
    API-->>User: 200 OK + token
```
````

**Source**: gitnexus processes → map each process step to a participant and message. `Read()` for function signatures and call targets.

**Notes**: Include 3-8 key workflows. Prioritize user-facing flows over internal batch jobs. Each diagram should have 4-10 messages — collapse internal helper calls into single messages.

---

### diagrams/behavioral/data-flow.md

```
# Data Flow Diagrams
```

H2 per data flow. Mermaid `flowchart LR` showing how data moves through the system.

#### H2 {Data Flow Name} (e.g., Request Processing Pipeline, ETL Pipeline)

One-line description.

````markdown
```mermaid
flowchart LR
    A[HTTP Request] --> B[Validation]
    B --> C{Valid?}
    C -->|Yes| D[Service Layer]
    C -->|No| E[400 Error Response]
    D --> F[Database]
    D --> G[Cache]
    F --> H[Response Builder]
    G --> H
    H --> I[HTTP Response]
```
````

**Source**: gitnexus processes (step sequences), `CONTEXT.signatures.md` (function signatures showing data transformations).

**Notes**: Show data transformation points — where data changes shape (serialization, validation, enrichment). Label edges with the data type when it changes (e.g., "JSON → Pydantic model → ORM object → SQL").

---

### diagrams/architecture/context-and-security.md

```
# System Context & Security Boundaries
```

#### H2 System Context Diagram

C4-style context diagram showing the system, its users, and external systems.

````markdown
```mermaid
flowchart TB
    subgraph External
        U[Users]
        A[Admin]
        S3[AWS S3]
        PG[PostgreSQL]
    end

    subgraph System["Project Name"]
        API[API Layer]
        SVC[Service Layer]
        WKR[Workers]
    end

    U -->|HTTPS| API
    A -->|HTTPS| API
    API --> SVC
    SVC --> PG
    SVC --> S3
    SVC --> WKR
```
````

**Source**: `architecture/system-overview.md` (External Services table), `CONTEXT.signatures.md` (entry points).

#### H2 Security Boundaries

Diagram showing trust zones and where authentication/authorization checks occur.

````markdown
```mermaid
flowchart LR
    subgraph Public["Public Zone"]
        LB[Load Balancer]
    end

    subgraph DMZ["DMZ"]
        API[API Gateway]
        AUTH[Auth Middleware]
    end

    subgraph Private["Private Zone"]
        SVC[Services]
        DB[(Database)]
    end

    LB --> API
    API --> AUTH
    AUTH -->|authenticated| SVC
    SVC --> DB
```
````

**Source**: `Grep` for middleware, auth decorators, security-related imports. `analysis/security-patterns.md` for findings context.

---

### diagrams/architecture/integration-patterns.md

```
# Integration Patterns
```

H2 per external integration. Mermaid diagrams showing how the system connects to each external service.

#### H2 {Service Name} Integration

````markdown
```mermaid
sequenceDiagram
    participant App as Application
    participant Client as S3 Client
    participant S3 as AWS S3

    App->>Client: upload_file(key, data)
    Client->>S3: PutObject
    S3-->>Client: 200 OK
    Client-->>App: S3 URL
```
````

**Configuration**:
| Setting | Value | Source |
|---|---|---|
| Bucket | `{bucket_name}` | `config.py:S3_BUCKET` |
| Region | `us-east-1` | `config.py:AWS_REGION` |

**Source**: `Grep` for client instantiation patterns (boto3, httpx, redis, etc.), `Read()` for configuration details.

---

### diagrams/structural/class-diagrams.md

```
# Class & Model Diagrams
```

H2 per model domain. Mermaid `classDiagram` blocks.

#### H2 {Domain} Models (e.g., User Domain, Order Domain)

````markdown
```mermaid
classDiagram
    class User {
        +int id
        +str email
        +str hashed_password
        +datetime created_at
        +validate_password(plain: str) bool
    }

    class UserRole {
        +int user_id
        +str role
    }

    class Session {
        +str token
        +int user_id
        +datetime expires_at
    }

    User "1" --> "*" UserRole : has
    User "1" --> "*" Session : owns
```
````

**Source**: `CONTEXT.signatures.md` (class definitions with fields), `reference/data-models.md` (field types), `Grep` for class inheritance and relationships.

**Notes**: Group related models into domain diagrams — do not create one massive class diagram. Show inheritance, composition, and association relationships. Include only public fields and key methods.

---

### diagrams/structural/component-and-deployment.md

```
# Component & Deployment Diagrams
```

#### H2 Component Diagram

Package-level dependency diagram.

````markdown
```mermaid
flowchart TB
    subgraph API["api/"]
        routes[routes.py]
        middleware[middleware.py]
    end

    subgraph Services["services/"]
        user_svc[user_service.py]
        billing[billing.py]
    end

    subgraph Data["data/"]
        repos[repositories.py]
        cache[cache.py]
    end

    routes --> user_svc
    routes --> billing
    middleware --> routes
    user_svc --> repos
    billing --> repos
    user_svc --> cache
```
````

**Source**: `deps.json` (internal dependencies), `architecture/dependencies.md`.

#### H2 Deployment Diagram

````markdown
```mermaid
flowchart TB
    subgraph Cloud["AWS"]
        subgraph ECS["ECS Cluster"]
            API[API Container]
            WKR[Worker Container]
        end
        RDS[(RDS PostgreSQL)]
        S3[S3 Bucket]
        SQS[SQS Queue]
    end

    LB[ALB] --> API
    API --> RDS
    API --> S3
    API --> SQS
    SQS --> WKR
    WKR --> RDS
```
````

**Source**: `Glob` for Dockerfile, docker-compose, terraform, CDK, CloudFormation. `Read()` for infrastructure definitions.

**Notes**: If no deployment infrastructure is defined in the repo, show a logical deployment diagram based on the detected stack (e.g., "Python CLI" → just show the CLI invocation flow).

---

## reference/ (4 files)

---

### reference/program-structure.md

```
# Program Structure
```

#### H2 Directory Tree

Full annotated file tree. Use code block with LOC annotations:

```
project-root/
├── src/                          (35,200 LOC)
│   ├── api/                      (8,400 LOC)
│   │   ├── __init__.py           (12 LOC)
│   │   ├── routes.py             (456 LOC)  — HTTP route definitions
│   │   └── middleware.py         (234 LOC)  — Auth + logging middleware
│   ├── services/                 (12,300 LOC)
│   │   ├── dispatch.py           (892 LOC)  — Job dispatch orchestration
│   │   └── ...
│   └── models/                   (3,200 LOC)
│       └── ...
├── tests/                        (9,800 LOC)
├── migrations/                   (2,100 LOC)
├── pyproject.toml
├── Dockerfile
└── README.md
```

**Source**: `CONTEXT.orientation.md` (tree structure), `files.all.txt` (complete manifest).

**Notes**: Annotate every directory with aggregate LOC. Annotate files with individual LOC and a dash-separated one-line description. For large directories (>20 files), show the top 5 by LOC and use `└── ... ({N} more files)`.

---

### reference/interfaces.md

```
# Interfaces & Protocols
```

H2 per interface category.

#### H2 Protocols (Python) / Interfaces (TypeScript)

For each protocol or interface:

**`{ClassName}`** — `{file}` ({LOC} LOC)

```python
class Repository(Protocol):
    def get(self, id: int) -> Model: ...
    def list(self, filters: dict) -> list[Model]: ...
    def save(self, entity: Model) -> None: ...
    def delete(self, id: int) -> None: ...
```

**Implementations**: `UserRepository` in `repos/user.py`, `OrderRepository` in `repos/order.py`

#### H2 Abstract Base Classes

Same format as Protocols.

#### H2 Type Aliases and Generics

| Alias | Definition | File |
|---|---|---|
| `UserId` | `NewType("UserId", int)` | `types.py:5` |
| `Handler[T]` | `Callable[[Request], T]` | `types.py:12` |

**Source**: `CONTEXT.signatures.md` (class and function signatures), `Grep` for `Protocol`, `ABC`, `interface`, `abstract`, `TypeAlias`, `NewType`.

**Notes**: Include complete method signatures with type annotations. Group by package if the codebase has multiple packages defining interfaces.

---

### reference/data-models.md

```
# Data Models
```

H2 per model category.

#### H2 Enums

| Enum | Values | File |
|---|---|---|
| `UserRole` | `admin`, `member`, `guest` | `models/enums.py:8` |
| `TaskStatus` | `pending`, `running`, `done`, `failed` | `models/enums.py:15` |

**Source**: `Grep` for `class.*Enum`, `CONTEXT.signatures.md`.

#### H2 Pydantic Models / Dataclasses

For each model:

**`{ModelName}`** — `{file}` ({LOC} LOC)

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `int` | — | Primary key |
| `email` | `str` | — | User email address |
| `role` | `UserRole` | `UserRole.member` | Access level |
| `created_at` | `datetime` | `now()` | Creation timestamp |

Validators/computed fields listed separately if present.

**Source**: `CONTEXT.signatures.md`, `Read()` for field definitions and validators.

#### H2 Database Tables / ORM Models

Same field table format as Pydantic models, plus:

| Relationship | Target | Type | Cascade |
|---|---|---|---|
| `roles` | `UserRole` | One-to-Many | delete-orphan |
| `sessions` | `Session` | One-to-Many | delete |

**Source**: `Grep` for SQLAlchemy `relationship`, Django model `ForeignKey`, Prisma `@relation`.

#### H2 API Request/Response Models

Grouped by endpoint:

**POST /api/users** — Create User

Request: `CreateUserRequest`
| Field | Type | Required | Validation |
|---|---|---|---|
| `email` | `str` | Yes | Email format |
| `password` | `str` | Yes | Min 8 chars |

Response: `UserResponse`
| Field | Type | Description |
|---|---|---|
| `id` | `int` | Created user ID |
| `email` | `str` | User email |

**Source**: `CONTEXT.signatures.md`, `Grep` for request/response model classes.

**Notes**: Exclude internal-only models from the API section. Focus on models that cross a boundary (API, message queue, file I/O).

---

### reference/api-reference.md

```
# API Reference
```

H2 per API surface.

#### H2 REST Endpoints

| Method | Path | Handler | Auth | Description |
|---|---|---|---|---|
| POST | `/api/users` | `create_user()` | JWT | Create new user |
| GET | `/api/users/:id` | `get_user()` | JWT | Get user by ID |
| DELETE | `/api/users/:id` | `delete_user()` | Admin | Delete user |

**Source**: `Grep` for route decorators (`@app.get`, `@router.post`, `app.use`), gitnexus `tool_map` or `route_map`.

#### H2 CLI Commands

| Command | Arguments | Description |
|---|---|---|
| `index` | `<path>` | Run deterministic index on repo |
| `scan` | `<path> [--scanners]` | Run security/quality scanners |
| `detect` | `<path>` | Auto-detect project type |

**Source**: `CONTEXT.signatures.md` (CLI entry point), `Grep` for `@app.command`, `click.command`, `cyclopts`.

#### H2 MCP Tools (if applicable)

| Tool | Parameters | Returns | Description |
|---|---|---|---|
| `bm25_search` | `query: str, top_k: int` | `list[SearchResult]` | BM25 ranked search |

**Source**: gitnexus `tool_map`, `Grep` for `@mcp.tool`, tool registration patterns.

#### H2 Public Module Exports

| Module | Exported Symbols | Description |
|---|---|---|
| `codeprobe.sarif` | `SarifReport`, `merge_sarif` | SARIF v2.1.0 models |
| `codeprobe.config` | `get_settings`, `Settings` | Configuration access |

**Source**: `Grep` for `__all__`, `CONTEXT.signatures.md` (public class/function signatures).

**Notes**: Only include intentionally public APIs. If `__all__` is defined, use it. Otherwise, include non-underscore-prefixed symbols from `__init__.py`.

---

## specialized/ (3 files)

---

### specialized/api-documentation.md

```
# API & Tool Documentation
```

Detailed documentation for each public API surface (more detail than `reference/api-reference.md`).

#### H2 {API Group} (e.g., User Management, Authentication)

For each endpoint/tool:

##### H3 {METHOD} {path} — {description}

**Handler**: `{function}()` in `{file}` ({LOC} LOC)

**Parameters**:

| Name | Location | Type | Required | Description |
|---|---|---|---|---|
| `email` | body | `string` | Yes | User email address |
| `page` | query | `integer` | No | Page number (default: 1) |
| `Authorization` | header | `string` | Yes | Bearer JWT token |

**Response** (200):
```json
{
  "id": 1,
  "email": "user@example.com",
  "created_at": "2024-01-15T10:30:00Z"
}
```

**Error responses**:
| Status | Condition | Body |
|---|---|---|
| 400 | Validation error | `{"detail": "Invalid email format"}` |
| 401 | Missing/expired token | `{"detail": "Not authenticated"}` |
| 409 | Email exists | `{"detail": "Email already registered"}` |

**Source**: `Read()` on handler functions, `CONTEXT.signatures.md` for signatures, `Grep` for validation rules and error responses.

**Notes**: Include example request/response bodies as JSON code blocks. Document all error responses, not just the happy path.

---

### specialized/database-schemas.md

```
# Database Schemas
```

#### H2 Migration History

| Order | Migration | Description | Date |
|---|---|---|---|
| 001 | `001_initial.py` | Create users, roles tables | 2024-01-10 |
| 002 | `002_add_sessions.py` | Add sessions table | 2024-02-15 |
| 003 | `003_add_indexes.py` | Add email unique index | 2024-03-01 |

**Source**: `Glob` for migration files (`**/migrations/*.py`, `**/migrate/*.sql`, `**/prisma/migrations/`), `Read()` for migration descriptions.

#### H2 Table Schemas

For each table:

##### H3 {table_name}

| Column | Type | Nullable | Default | Constraints |
|---|---|---|---|---|
| `id` | `INTEGER` | No | autoincrement | PRIMARY KEY |
| `email` | `VARCHAR(255)` | No | — | UNIQUE |
| `role` | `VARCHAR(50)` | No | `'member'` | CHECK IN ('admin','member','guest') |
| `created_at` | `TIMESTAMP` | No | `NOW()` | — |

**Indexes**:
| Name | Columns | Type |
|---|---|---|
| `ix_users_email` | `email` | UNIQUE |
| `ix_users_created` | `created_at` | B-TREE |

**Relationships**:
| Foreign Key | References | On Delete |
|---|---|---|
| `user_roles.user_id` | `users.id` | CASCADE |

**Source**: `Grep` for table definitions (SQLAlchemy `Column`, Django `models.Field`, Prisma `model`), migration files, `Read()` for column definitions.

**Notes**: If the project uses an ORM without explicit migrations, derive the schema from ORM model definitions. If no database is detected, state "No database schema detected" and omit the table sections.

---

### specialized/infrastructure.md

```
# Infrastructure & DevOps
```

#### H2 Containerization

For each Dockerfile or docker-compose service:

- **File**: `{path}` ({LOC} LOC)
- **Base image**: `{image}:{tag}`
- **Build stages**: {N} stages ({names})
- **Exposed ports**: {list}
- **Key build args / env vars**: {list}

**Source**: `Glob` for `Dockerfile*`, `docker-compose*.yml`, `Read()` for contents.

#### H2 CI/CD Pipeline

| Stage | Trigger | What it does | Config file |
|---|---|---|---|
| Lint | Every push | ruff check, ruff format --check | `.gitlab-ci.yml:lint` |
| Test | Every push | pytest with coverage | `.gitlab-ci.yml:test` |
| Build | Tag push `v*` | Build wheel, push to registry | `.gitlab-ci.yml:release` |

**Source**: `Glob` for `.gitlab-ci.yml`, `.github/workflows/*.yml`, `Jenkinsfile`, `Read()` for pipeline definitions.

#### H2 Task Runner

| Task | Command | Description |
|---|---|---|
| `install` | `uv sync` | Install all dependencies |
| `test` | `uv run pytest` | Run test suite |
| `lint` | `uvx ruff check .` | Lint Python code |
| `build` | `uv build` | Build distribution |

**Source**: `Read()` on `mise.toml`, `Makefile`, `package.json` scripts, `justfile`.

#### H2 Git Hooks

| Hook | Tool | Checks |
|---|---|---|
| pre-commit | lefthook | ruff check+fix, ruff format, ty check, betterleaks |
| commit-msg | commitizen | Conventional commit validation |
| pre-push | lefthook | lint, typecheck, test, semgrep OWASP |

**Source**: `Glob` for `.lefthook.yml`, `.pre-commit-config.yaml`, `.husky/`, `Read()` for hook definitions.

**Notes**: Include only infrastructure that exists in the repo. If there's no CI/CD config, state "No CI/CD configuration found in repository" rather than omitting silently.

---

## technical-debt/ (4 files)

---

### technical-debt/summary.md

```
# Technical Debt — Detailed Findings
```

#### H2 Severity Distribution

| Severity | Count | Categories |
|---|---|---|
| Critical | 2 | Security (SQL injection, hardcoded secret) |
| High | 8 | Complexity (3), Type errors (5) |
| Medium | 23 | Dead code (15), Lint (8) |
| Low | 12 | Style (12) |

#### H2 Security Findings

Per-finding detail:

| # | Rule | Severity | File | Line | Description |
|---|---|---|---|---|---|
| 1 | sql-injection | Critical | `handler.py` | 42 | User input in SQL query |

**Source**: `semgrep_auto.json`, `semgrep_owasp.json`.

#### H2 Complexity Debt

| Function | File | CC | Lines | Recommendation |
|---|---|---|---|---|
| `dispatch_task` | `dispatch.py` | 42 | 145 | Extract into 4-5 smaller functions |

**Source**: `complexity.json` (CC > 15).

#### H2 Dead Code

| Symbol | Type | File | Line | Confidence |
|---|---|---|---|---|
| `old_handler()` | function | `handlers.py` | 234 | 90% |
| `LegacyModel` | class | `models.py` | 56 | 80% |

**Source**: `dead_code_py.json`, `dead_code_ts.json`.

#### H2 Type Safety Issues

| Error | File | Line | Description |
|---|---|---|---|
| Missing return type | `auth.py` | 45 | Function returns `str | None` but annotated as `str` |

**Source**: `typecheck.json`.

#### H2 Lint Violations (by category)

Group by lint category (correctness, security, style, performance):

| Category | Count | Top Rules |
|---|---|---|
| Correctness | 12 | F841 (unused var), B006 (mutable default) |
| Style | 26 | E501 (line length), I001 (import order) |

**Source**: `lint.json`.

**Notes**: Every finding must cite the source scanner and the exact file:line. This file is the exhaustive inventory — the root `technical-debt-report.md` is the executive summary.

---

### technical-debt/outdated-components.md

```
# Outdated Components
```

#### H2 Runtime & Language Versions

| Component | Current | Latest Stable | Status | Risk |
|---|---|---|---|---|
| Python | 3.11 | 3.13 | 2 minor behind | Medium |
| Node.js | 18 | 22 | 2 major behind | High |

**Source**: `heuristic_summary.json` (detected versions), context7 for latest stable versions.

#### H2 Framework Versions

| Framework | Current | Latest | EOL Date | Risk |
|---|---|---|---|---|
| FastAPI | 0.100 | 0.115 | N/A | Low |
| SQLAlchemy | 1.4 | 2.0 | Q4 2024 | High |

**Source**: `deps.json` (declared versions), context7 for latest versions and EOL dates.

#### H2 Dependencies with Known Vulnerabilities

| Package | Version | CVE | CVSS | Fix Version |
|---|---|---|---|---|
| requests | 2.28.0 | CVE-2023-32681 | 6.1 | 2.31.0 |

**Source**: `scan.sarif` (osv-scanner, pip-audit, npm-audit results).

**Notes**: If no vulnerability data is available, state "No vulnerability scan data available — run `codeprobe scan . --scanners osv,pip_audit` to generate."

---

### technical-debt/maintenance-burden.md

```
# Maintenance Burden Analysis
```

#### H2 High-Churn Areas

Files that change most frequently — these are maintenance hotspots:

| Rank | File | Commits (90d) | Authors | Findings | Assessment |
|---|---|---|---|---|---|
| 1 | `dispatch.py` | 45 | 3 | 12 | Refactor candidate |
| 2 | `handlers.py` | 38 | 4 | 8 | Monitor |

**Source**: `git_hotspots.json`, cross-referenced with finding counts from lint/typecheck/semgrep.

**Notes**: Assessment criteria: "Refactor candidate" if churn > 30 AND findings > 5; "Monitor" if churn > 20 OR findings > 5; "Stable" otherwise.

#### H2 Bus Factor Risk

Files with single-author ownership:

| File | LOC | Primary Author | Author % | Risk |
|---|---|---|---|---|
| `billing/processor.py` | 456 | developer-a | 95% | High |
| `auth/oauth.py` | 234 | developer-b | 88% | Medium |

**Source**: `Bash` (`git log --format='%aN' -- {file} | sort | uniq -c | sort -rn`), `git_hotspots.json`.

**Notes**: Risk = High if single author owns >90% of commits and file LOC > 200. Medium if >80%. Exclude test files and generated files.

#### H2 Test Coverage Gaps

| Area | Source Files | Test Files | Ratio | Risk |
|---|---|---|---|---|
| `services/billing/` | 5 (1,200 LOC) | 1 (120 LOC) | 10% | High |
| `api/routes/` | 8 (2,400 LOC) | 6 (1,800 LOC) | 75% | Low |

**Source**: `Glob` for test files matching source directories, LOC comparison from `CONTEXT.orientation.md`.

**Notes**: This is a heuristic — ratio of test LOC to source LOC. Not a substitute for actual coverage measurement, but useful when coverage data is unavailable.

---

### technical-debt/remediation-plan.md

```
# Remediation Plan
```

#### H2 Priority 1 — Critical (Fix This Sprint)

For each critical item:

##### {N}. {Action title}

- **Finding**: {description} — `{file}:{line}`
- **Scanner**: {tool name}
- **Impact**: {what breaks or what risk exists}
- **Fix approach**: {specific steps}
- **Estimated scope**: {N files, N functions to modify}
- **Dependencies**: {what must be done first}

#### H2 Priority 2 — High (Fix This Quarter)

Same format as Priority 1.

#### H2 Priority 3 — Medium (Backlog)

Summarized as a table:

| # | Finding | File | Approach | Scope |
|---|---|---|---|---|
| 1 | Dead function `old_handler` | `handlers.py:234` | Delete + verify no callers | 1 file |
| 2 | High CC in `dispatch_task` | `dispatch.py:45` | Extract 4 helper functions | 1-2 files |

#### H2 Priority 4 — Low (Opportunistic)

Single table, no detailed descriptions:

| # | Finding | File | Category |
|---|---|---|---|
| 1 | Line too long (E501) | `utils.py:89` | Style |
| 2 | Import not sorted (I001) | `models.py:3` | Style |

**Source**: All findings from `technical-debt/summary.md`, prioritized by: security > correctness > complexity > dead code > style, weighted by blast radius (gitnexus impact) and churn (git_hotspots.json).

**Notes**: Each remediation item must link back to the finding in `technical-debt/summary.md`. Priority 1 items must have specific fix approaches — not "refactor this." Priorities 3-4 can be summarized in tables.

---

## migration/ (3 files)

---

### migration/component-order.md

```
# Migration Component Order
```

Dependency-based sequence for migrating, upgrading, or refactoring components. Leaf dependencies first, entry points last.

#### H2 Dependency Tiers

| Tier | Components | Rationale |
|---|---|---|
| 0 (Foundation) | `models/base.py`, `config.py`, `utils/` | No internal dependencies — safe to change first |
| 1 (Core) | `models/*.py`, `data/repos.py` | Depends only on Tier 0 |
| 2 (Services) | `services/*.py` | Depends on Tier 0 + 1 |
| 3 (API) | `api/routes.py`, `api/middleware.py` | Depends on all lower tiers |
| 4 (Entry) | `cli.py`, `main.py` | Top-level — migrate last |

**Source**: `deps.json` (topological sort of internal dependency graph), gitnexus `cypher` for import relationships.

#### H2 Migration Sequence

Numbered list — each step specifies what to migrate and what to test:

1. **Tier 0 — Foundation modules**: Migrate `config.py`, `models/base.py`, `utils/`. Test: unit tests for each module pass.
2. **Tier 1 — Core models**: Migrate all model definitions. Test: model serialization tests pass.
3. ...

**Source**: Derived from Dependency Tiers, cross-referenced with `architecture/dependencies.md`.

#### H2 Risk Assessment

| Component | Risk | Reason | Mitigation |
|---|---|---|---|
| `config.py` | High | 18 dependents | Feature flag old/new config |
| `dispatch.py` | High | CC=42, 45 commits/90d | Parallel implementation |
| `models/base.py` | Medium | 24 importers, but simple | Good test coverage |

**Source**: gitnexus `impact` (blast radius), `git_hotspots.json` (churn), `complexity.json`.

---

### migration/test-specifications.md

```
# Test Specifications
```

#### H2 Test Framework

| Aspect | Value |
|---|---|
| Framework | pytest |
| Async mode | `asyncio_mode = "auto"` |
| Coverage tool | pytest-cov |
| Fixture location | `tests/conftest.py` |
| Total tests | 145 |

**Source**: `Read()` on `pyproject.toml` (test configuration), `Glob` for test files, `Bash` (`uv run pytest --collect-only -q | tail -1` for test count).

#### H2 Test Markers and Categories

| Marker | Count | Purpose |
|---|---|---|
| `@pytest.mark.slow` | 12 | Integration tests > 5s |
| `@pytest.mark.db` | 28 | Requires database |
| `@pytest.mark.asyncio` | 45 | Async tests |
| (unmarked) | 60 | Unit tests |

**Source**: `Grep` for `@pytest.mark`, `Read()` on `pyproject.toml` for marker definitions.

#### H2 Test Suite Inventory

| Test File | Tests | Covers |
|---|---|---|
| `tests/test_auth.py` | 12 | `services/auth.py` |
| `tests/test_dispatch.py` | 8 | `services/dispatch.py` |
| `tests/test_models.py` | 24 | `models/*.py` |

**Source**: `Glob` for `tests/test_*.py` and `tests/**/test_*.py`, `Bash` for per-file test counts.

#### H2 Coverage Gaps

Source modules without corresponding test files:

| Source Module | LOC | Test File | Status |
|---|---|---|---|
| `services/billing.py` | 456 | — | Missing |
| `utils/crypto.py` | 123 | — | Missing |
| `api/routes.py` | 654 | `tests/test_routes.py` (3 tests) | Under-tested |

**Source**: Cross-reference `Glob` for source files vs. test files. "Under-tested" if test-to-source LOC ratio < 20%.

---

### migration/validation-criteria.md

```
# Validation Criteria
```

Checklist for verifying that migration/upgrade/refactoring is complete and correct.

#### H2 Functional Validation

| # | Criterion | How to Verify | Pass Condition |
|---|---|---|---|
| 1 | All existing tests pass | `uv run pytest` | Exit code 0 |
| 2 | No new type errors | `uv run ty check` | Error count ≤ baseline ({N}) |
| 3 | No new lint violations | `uvx ruff check .` | Violation count ≤ baseline ({N}) |
| 4 | No new SAST findings | `uv run codeprobe scan .` | Finding count ≤ baseline ({N}) |

**Source**: Baseline counts from `heuristic_summary.json` and current analysis artifacts.

#### H2 Security Validation

| # | Criterion | How to Verify | Pass Condition |
|---|---|---|---|
| 1 | No credential leaks | betterleaks scan | 0 findings |
| 2 | No new OWASP findings | semgrep OWASP rules | Count ≤ baseline ({N}) |
| 3 | No vulnerable dependencies | osv-scanner | 0 critical/high CVEs |

#### H2 Performance Validation

| # | Criterion | How to Verify | Pass Condition |
|---|---|---|---|
| 1 | No new god functions | radon CC check | Max CC ≤ baseline ({N}) |
| 2 | No increase in coupling | git co-change analysis | Top coupling ≤ baseline |
| 3 | Build time acceptable | `time uv run codeprobe scan .` | ≤ {N}s |

#### H2 Documentation Validation

| # | Criterion | How to Verify | Pass Condition |
|---|---|---|---|
| 1 | All public APIs documented | Cross-reference exports with docs | 100% coverage |
| 2 | Architecture diagrams current | Manual review | Diagrams match code |
| 3 | CHANGELOG updated | `Read()` on CHANGELOG.md | Entry for current version |

**Source**: Baselines pulled from `heuristic_summary.json` at documentation generation time. Agents should fill in the `{N}` placeholders with actual current values.

**Notes**: Every criterion must have a concrete verification command — no subjective assessments like "code looks good." Baselines should be filled with the actual numbers from the current analysis run so that regressions are detectable.
