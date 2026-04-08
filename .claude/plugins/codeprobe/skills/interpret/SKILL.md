---
name: codeprobe-interpret
description: "Interpret codeprobe scan results and produce a structured report. Use when user says 'interpret scan', 'explain findings', 'what did the scan find', 'scan report', 'show scan results', 'analyze SARIF', 'explain the errors', 'code quality report', 'what are the issues', or 'summarize findings'."
---

# Interpret Codeprobe Scan Results

Analyze `.codeprobe/scan.sarif` (merged SARIF v2.1.0) and produce a structured findings report with risk hotspots and prioritized remediation actions.

## Data Sources

### Primary: `.codeprobe/scan.sarif`

The merged SARIF file contains one `run` per scanner tool. Each run has:
- `tool.driver.name` -- scanner name (ruff, ty, semgrep, bandit, betterleaks, osv, vulture, radon, gitnexus)
- `tool.driver.rules[]` -- rule definitions with descriptions
- `results[]` -- individual findings, each with:
  - `ruleId` -- rule identifier (e.g., `E501`, `B101`, `python.lang.security.audit.dangerous-eval`)
  - `level` -- severity: `error`, `warning`, `note`, `none`
  - `message.text` -- human-readable description
  - `locations[].physicalLocation.artifactLocation.uri` -- file path
  - `locations[].physicalLocation.region.startLine` -- line number

### Secondary: `.codeprobe/heuristic_summary.json`

If the index has been run (`codeprobe index .`), this file provides enriched context:

```json
{
  "volume": { "total_files": 113, "total_lines": 12500, "languages": {"py": 85, "ts": 28} },
  "health": {
    "semgrep_findings": {"critical": 0, "high": 2, "medium": 5, "low": 3, "info": 1},
    "owasp_findings": {"injection": 1, "auth": 0},
    "type_errors": 12,
    "lint_violations": 45,
    "dead_code_symbols": 8,
    "avg_cyclomatic_complexity": 4.2
  },
  "git": {
    "total_commits_analyzed": 342,
    "active_contributors": 5,
    "most_coupled_pairs": ["src/auth.py <-> src/middleware.py"]
  },
  "complexity": {
    "top_complex_functions": [
      {"name": "process_request", "file": "src/handler.py", "lines": "42-120", "complexity": 15}
    ],
    "bus_factor_risks": ["src/core/ (1 contributor, 12 files)"]
  },
  "gitnexus": {
    "indexed": true,
    "repo_name": "my-repo",
    "community_count": 8,
    "process_count": 15,
    "symbol_count": 450,
    "top_communities": [{"name": "auth", "symbols": 45, "cohesion": 0.82}]
  }
}
```

### Optional: GitNexus MCP Tools

If GitNexus MCP is available, use it for structural context:

- `mcp__gitnexus__context` -- Get codebase overview and check index freshness
- `mcp__gitnexus__impact` -- Assess blast radius for files with many findings (helps prioritize which findings to fix first based on how many dependents are affected)
- `mcp__gitnexus__query` -- Find execution flows related to files with findings

### Optional: `.codeprobe/git_hotspots.json`

Cross-reference findings with git churn data. Files with both high churn AND many findings are risk hotspots.

```json
{
  "hotspots": [
    {"path": "src/handler.py", "commits": 45, "percentage": 22.5}
  ],
  "total_commits_analyzed": 200
}
```

## Analysis Procedure

### 1. Read SARIF File

Read `.codeprobe/scan.sarif` and parse the JSON. Count findings by:
- **Tool**: Group results by `run.tool.driver.name`
- **Severity**: Count `error`, `warning`, `note` per tool
- **Category**: Map tools to categories using the scanner catalog:
  - lint: ruff
  - typecheck: ty
  - sast: semgrep, bandit
  - secrets: betterleaks
  - deps: osv
  - complexity: radon
  - dead-code: vulture
  - graph: gitnexus

### 2. Read Supplementary Data

If `.codeprobe/heuristic_summary.json` exists, read it for:
- Volume context (repo size, languages, frameworks)
- Pre-computed health metrics
- Git history signals (hotspots, coupling, bus factor)
- Complexity data (top complex functions)
- GitNexus structural metadata (communities, processes)

If `.codeprobe/git_hotspots.json` exists, read it for churn data.

### 3. Cross-Reference Findings with Hotspots

For each file that appears in both SARIF results AND git hotspots:
- Flag as a **risk hotspot** (high churn + many findings = high risk of regression)
- These files should be prioritized for remediation

### 4. Identify Critical Findings

Select the top 10 most critical findings, prioritized by:
1. `error` level findings (always included)
2. Security findings from semgrep/bandit (SAST category)
3. Secrets findings from betterleaks
4. Dependency vulnerabilities from osv
5. Type errors from ty
6. High-complexity functions (radon complexity > 10)

### 5. Generate Structural Context (if GitNexus available)

For files with the most findings, check their blast radius:
- Use `mcp__gitnexus__impact` with `direction: "upstream"` to see how many other symbols depend on the file
- A file with 5 findings AND 30 upstream dependents is far more critical than a file with 5 findings and 0 dependents

## Report Format

Generate this structured markdown report:

### Executive Summary

2-3 sentences covering:
- Total finding count and severity breakdown
- Most concerning category (security, type safety, complexity, etc.)
- Overall code health assessment (healthy, needs attention, critical)

### Findings Dashboard

```
| Tool         | Category   | Errors | Warnings | Notes | Total |
|-------------|------------|--------|----------|-------|-------|
| ruff        | lint       |      2 |       15 |     8 |    25 |
| ty          | typecheck  |      5 |        3 |     0 |     8 |
| semgrep     | sast       |      0 |        2 |     1 |     3 |
| bandit      | sast       |      1 |        4 |     0 |     5 |
| betterleaks | secrets    |      0 |        0 |     0 |     0 |
| osv         | deps       |      0 |        1 |     0 |     1 |
| vulture     | dead-code  |      0 |        0 |     3 |     3 |
| radon       | complexity |      0 |        2 |     5 |     7 |
| **Total**   |            |  **8** |   **27** | **17**| **52**|
```

### Critical Findings

List the top 10 most severe findings:

```
1. [ERROR] semgrep: SQL injection risk
   File: src/db/queries.py:42
   Rule: python.lang.security.audit.formatted-sql-query
   Impact: User input flows directly into SQL query string

2. [ERROR] ty: Type mismatch in return value
   File: src/api/handlers.py:88
   Rule: invalid-return-type
   Impact: Function declares str return but returns None on error path
```

### Risk Hotspots

Files that have BOTH high git churn AND multiple findings:

```
| File | Churn Rank | Findings | Categories | Blast Radius |
|------|-----------|----------|------------|-------------|
| src/handler.py | #1 (45 commits) | 12 | lint, type, complexity | 30 dependents |
| src/auth.py | #3 (28 commits) | 8 | sast, lint | 22 dependents |
```

### Recommended Actions

Prioritized remediation list, ordered by impact:

```
1. **Fix SQL injection in src/db/queries.py:42** [SECURITY]
   Use parameterized queries instead of string formatting.
   Blast radius: 30 upstream dependents affected.

2. **Add type annotations to src/api/handlers.py** [TYPE SAFETY]
   5 type errors in this file. High churn (28 commits) means this will keep breaking.

3. **Reduce complexity in process_request (CC=15)** [MAINTAINABILITY]
   Extract helper functions for the 3 nested conditional branches.

4. **Remove 8 dead code symbols** [CLEANUP]
   Run: uv run codeprobe scan . --scanners vulture
```

## Reference Models

The report structure aligns with codeprobe's Pydantic output models in `src/codeprobe/models/output.py`:

- `RiskProfile` -- overall risk level with per-area profiles
- `AreaRiskProfile` -- per-area risk with blast_radius, churn_rank, complexity_score, review_recommendation
- `CodeHealthMetrics` -- duplication_percentage, unused_symbol_count, code_smell_count
- `ArchitecturalRisk` -- description, severity, location, mitigation
- `ChangeVerdict` -- verdict tier (auto_merge/single_review/dual_review/expert_review/block) with signals
