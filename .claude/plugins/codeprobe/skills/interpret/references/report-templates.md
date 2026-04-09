# Report Templates — Progressive Disclosure Layers

Output templates for the four-layer interpret report. Each layer builds on the previous, requiring progressively more agentic capability (file reads, graph queries, code synthesis).

---

## Layer 1: Dashboard

Static counts and tables. Any CLI tool could produce this.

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

### Risk Hotspots

Files that have BOTH high git churn AND multiple findings:

```
| File | Churn Rank | Findings | Categories | Blast Radius |
|------|-----------|----------|------------|-------------|
| src/handler.py | #1 (45 commits) | 12 | lint, type, complexity | 30 dependents |
| src/auth.py | #3 (28 commits) | 8 | sast, lint | 22 dependents |
```

---

## Layer 2: Deep Finding Analysis

For each error-level or security finding, read the actual source file at the finding location and produce a contextual explanation.

**How to produce**: For each critical finding, use the `Read` tool to read the file at the reported line (with ~10 lines of surrounding context). Then explain:

1. **What the code does** — describe the function/block in plain language
2. **Why the scanner flagged it** — connect the rule to the specific code pattern
3. **What could go wrong** — concrete consequence, not abstract risk

### Template

For each of the top critical findings:

```markdown
#### Finding: {rule_id} — {one-line summary}

**Location**: `{file_path}:{line}` | **Scanner**: {tool} | **Severity**: {level}

**Code context**:
\```python
# Read from the actual file — show ~10 lines centered on the finding
def process_query(user_input: str) -> list[dict]:
    query = f"SELECT * FROM users WHERE name = '{user_input}'"  # ← line 42
    return db.execute(query)
\```

**What this does**: Builds a SQL query by interpolating user input directly
into the query string, then executes it against the database.

**Why it's flagged**: The `user_input` parameter flows unsanitized into
a SQL string. An attacker can inject arbitrary SQL (e.g., `'; DROP TABLE users; --`).

**What breaks**: Any caller of `process_query` that passes external input
is a potential injection vector. This is exploitable if the function is
reachable from an HTTP handler or CLI argument.
```

---

## Layer 3: Execution Flow Risk

For the riskiest findings, trace the execution flows they participate in. A security finding in a utility function is different from one on the main request path. This layer answers: "How does a user's action reach this vulnerable code, and what happens after?"

**How to produce**:
1. Use `mcp__gitnexus__query` with the function or file name to find which execution flows (processes) it participates in
2. Use `mcp__gitnexus__impact` with `direction: "upstream"` to find all callers
3. Use `mcp__gitnexus__context` on the function to see its full neighborhood (callers, callees, community)
4. **Read the entry point** (e.g., the HTTP handler or CLI command) to confirm the flow is reachable from external input

### Template

For each finding that participates in a critical execution flow:

```markdown
#### Flow Risk: {finding_summary}

**Finding**: `{rule_id}` in `{file}:{line}`
**Execution flows**: Participates in {N} processes: {process_1}, {process_2}, ...
**Entry points**: Reachable from `{handler_file}:{handler_function}` (HTTP POST /api/users)

**Call chain** (from entry point to vulnerable code):
1. `api/routes.py:create_user()` — HTTP handler, receives `request.body`
2. `services/user_service.py:register()` — passes `name` param unvalidated
3. → `db/queries.py:process_query()` ← **finding here** (SQL injection)

**Blast radius**: {N} upstream dependents. If this function's behavior changes
or is exploited, these {N} callers are affected: {list top 5}.

**Severity amplifier**: This finding is on a {public-facing | internal-only | background}
path with {high | low} traffic. Combined risk: {CRITICAL | HIGH | MEDIUM}.
```

**When to skip**: If findings are all low-severity lint issues (style, naming) or if GitNexus index is not available. Do not trace execution flows for an unused import warning.

---

## Layer 4: Remediation Previews

For the highest-priority findings, draft what the fix looks like. Show before/after code so the user can review and apply. This is the layer where the agent stops describing problems and starts solving them.

**How to produce**:
1. Read the full function/block containing the finding
2. Draft the minimal fix that resolves the specific issue
3. If the fix changes a function signature, check `mcp__gitnexus__impact` to identify callers that need updating
4. Show before/after with enough context to apply

### Template

```markdown
#### Fix: {rule_id} in `{file}:{line}`

**Before**:
\```python
def process_query(user_input: str) -> list[dict]:
    query = f"SELECT * FROM users WHERE name = '{user_input}'"
    return db.execute(query)
\```

**After**:
\```python
def process_query(user_input: str) -> list[dict]:
    query = "SELECT * FROM users WHERE name = %s"
    return db.execute(query, (user_input,))
\```

**What changed**: Replaced string interpolation with parameterized query.
The database driver handles escaping.

**Callers affected**: None — function signature unchanged.
```

**When to skip**: For findings that require architectural changes (e.g., "reduce cyclomatic complexity"), do not draft code. Instead, describe the decomposition strategy and which functions to extract. Code-level fixes are for issues with clear, mechanical remediation.

---

## Closing: Recommended Actions

After all layers, close with a prioritized punch list. This collapses the layers back into actionable next steps, ordered by:

1. Security findings on reachable execution flows (Layer 3 informed)
2. Type/correctness errors in high-blast-radius code (Layer 2 + graph)
3. Complexity hotspots with high churn (Layer 1 cross-reference)
4. Dead code and style cleanup (Layer 1 only)

Each action should reference which layer provided the evidence.
