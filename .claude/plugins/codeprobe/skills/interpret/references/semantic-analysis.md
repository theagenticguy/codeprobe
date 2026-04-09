# Semantic Analysis — Beyond Syntax and Structure

Patterns that only an agent reading code with understanding can detect. Scanners find syntax-level issues. The graph finds structural-level issues. Semantic analysis finds **meaning-level** issues: incompatible assumptions, unasserted invariants, and domain logic concentration.

This is not a separate analysis pass. It is an **opportunistic overlay** on Layers 2 and 3. While reading source code at finding locations and tracing execution flows, observe and report these patterns when they appear.

---

## 1. Impedance Mismatch

Two modules or layers make incompatible assumptions about the data that flows between them.

### When to Look

- Findings cluster at module boundaries (e.g., type errors where one module calls another)
- Graph shows tightly coupled modules with different change patterns or contributors
- Community edges in the graph — where one functional area calls into another

### What to Look For

| Pattern | Example | Why It's Missed by Scanners |
|---|---|---|
| Type narrowing that loses information | `datetime` → `str` → reparsed with different timezone rules | Each side is type-correct in isolation |
| Serialization format mismatch | Producer writes `camelCase` JSON, consumer expects `snake_case` | No static rule checks cross-module key naming |
| Null/error handling style clash | Module A returns `None` on failure, Module B raises exceptions | Each is internally consistent |
| Pagination assumption mismatch | Caller paginates (100 at a time), callee assumes complete list and calls `max()` | Both sides handle lists correctly in their own context |
| Unit/format disagreement | One side uses seconds, the other milliseconds; one uses UTC, the other local time | Values are the right type (`int`, `datetime`) but wrong semantics |

### How to Detect

1. Identify module boundaries via graph communities or directory structure
2. Read the function signatures and data models on both sides of a boundary
3. Compare assumptions: types, null handling, ordering, format, units
4. Flag when assumptions diverge silently (no validation, no conversion, no assertion)

### Graph Support

- `mcp__gitnexus__impact` with a boundary function shows which community the callers come from vs. the callees
- `mcp__gitnexus__context` on a function reveals its community membership — if it bridges two communities, it's a mismatch hotspot

### Report Template

```markdown
#### Impedance Mismatch: {module_a} ↔ {module_b}

**Boundary**: `{function}` in `{file}:{line}`
**Communities**: Called by {community_a} symbols, calls into {community_b} symbols

**Mismatch**: {module_a} passes timestamps as naive `datetime` objects (no timezone).
{module_b} formats them with `strftime` assuming UTC. In production, the server
runs in US-East, so all timestamps silently shift by 5 hours.

**Evidence**: Read `{file_a}:{line}` (producer) and `{file_b}:{line}` (consumer).
No timezone conversion or assertion at the boundary.

**Risk**: Silent data corruption. No scanner flags this because both sides are type-correct.
```

---

## 2. Implicit Invariants

Assumptions the code relies on but never asserts. These are latent bugs — they work today because all current callers happen to satisfy the assumption, but any new caller can violate it silently.

### When to Look

- Type errors or runtime-risk findings appear (these often surface near implicit invariants)
- Functions with high fan-in — more callers = more chances for violated assumptions
- Functions that index into collections, divide, or access optional fields without guards

### What to Look For

| Pattern | Example | Latent Risk |
|---|---|---|
| Non-empty assumption | `items[0]` or `max(items)` without empty check | New caller passes empty list → `IndexError` |
| Ordering assumption | Binary search or dedup logic on unsorted input | New caller passes unsorted data → wrong results silently |
| Uniqueness assumption | `dict(pairs)` assuming no duplicate keys | Duplicate key → silent data loss |
| Initialization assumption | Reads `self.connection` without checking if `connect()` was called | New usage pattern skips init → `AttributeError` |
| Format assumption | `value.split(':')[1]` assuming colon-delimited | Input without colon → `IndexError` |
| Numeric range assumption | Division without zero check, array index without bounds check | Edge case input → crash |

### How to Detect

1. Read the function body — identify unchecked access patterns (indexing, splitting, dividing)
2. Read 2-3 callers via graph — check whether they all satisfy the implicit assumption
3. If even one caller *might* violate it, flag the invariant as implicit and unprotected
4. Check whether the function's docstring or type signature communicates the assumption (if not, it's truly implicit)

### Graph Support

- `mcp__gitnexus__impact` with `direction: "upstream"` lists all callers. High fan-in functions are the highest-value targets for invariant analysis.
- Read a sample of callers to check whether the invariant holds across all call sites.

### Report Template

```markdown
#### Implicit Invariant: {function_name} assumes {assumption}

**Location**: `{file}:{line}`
**Fan-in**: {N} callers
**Assumption**: The `items` parameter is non-empty. Code accesses `items[0]` on line {X}
without a guard.

**Caller audit** (sampled {M} of {N}):
- `{caller_1}` — passes filtered queryset, could be empty ⚠️
- `{caller_2}` — passes hardcoded list, always non-empty ✓
- `{caller_3}` — passes user input, no validation ⚠️

**Risk**: {M} of {N} callers can violate this invariant. No assertion, no type-level
constraint (`list[T]` allows empty), no docstring mention.

**Recommendation**: Add an explicit guard or narrow the type (e.g., annotate
as `Sequence[T]` with a runtime `assert len(items) > 0` or use a `NonEmpty` type).
```

---

## 3. Business Logic Identification

Distinguishing domain-rule code from infrastructure plumbing. A finding's severity depends on whether it lives in business logic (high impact, domain-specific, hard to test) or infrastructure (lower impact, generic, usually well-tested).

### When to Look

- Always during Layer 2 and Layer 3 — every finding should be contextualized as "business logic" or "infrastructure"
- When prioritizing findings — use this classification to adjust severity
- When the user asks "what's the riskiest part of this codebase?" — business logic concentration is the answer

### Structural Signals

| Signal | Indicates | How to Detect |
|---|---|---|
| High fan-in | Core domain function — many parts of the system depend on this | `mcp__gitnexus__impact` upstream count |
| High fan-out | Orchestrator/workflow — coordinates multiple subsystems | `mcp__gitnexus__context` callee count |
| Decision density | Business rules — many conditionals in a small area | Radon complexity score + reading the code |
| Domain vocabulary | Domain-specific names (e.g., `calculate_premium`, `validate_order`, `apply_discount`) | Reading function/class names |
| Process participation | Appears in many execution flows | `mcp__gitnexus__query` process count |
| Low test coverage + high complexity | Untested business logic = highest risk | Cross-reference findings with radon + vulture |

### Classification

When reading code at a finding location, classify the surrounding context:

- **Business logic**: Implements domain rules, pricing, validation, workflows, state machines. Findings here are high-severity regardless of scanner level.
- **Orchestration**: Coordinates calls between subsystems. Findings here affect reliability and error handling.
- **Infrastructure**: HTTP handling, serialization, logging, configuration, database access patterns. Findings here are important but usually have well-known fixes.
- **Utility**: Pure functions, string manipulation, date formatting. Findings here are low-severity unless the utility has high fan-in.

### Severity Adjustment

Use business logic classification to adjust finding priority in the report:

```
Base severity (from scanner) × Business logic multiplier = Adjusted severity

Infrastructure finding (warning) × 1.0 = warning
Business logic finding (warning) × 1.5 = elevated to error-equivalent priority
Untested business logic finding (warning) × 2.0 = treat as critical
```

This is not a literal formula — it's a mental model for prioritization. A `warning`-level finding in core billing logic should be reported ahead of an `error`-level finding in a dev-only utility.

### Report Template

```markdown
#### Business Logic Concentration: {area_name}

**Files**: `{file_1}`, `{file_2}`, `{file_3}`
**Classification**: Domain logic — implements {domain_concept}
**Structural signals**: Fan-in {N}, participates in {M} execution flows,
avg complexity {CC}

**Findings in this area**: {count} findings ({error_count} errors, {warning_count} warnings)
**Severity adjustment**: Elevated — these findings are in core domain logic
with {N} dependents and no test coverage for the flagged paths.

**Key concern**: `{function}` (CC={complexity}) implements {business_rule}
with {finding_count} findings. This is the highest-risk function in the codebase
by combined structural importance and finding density.
```

---

## Integration with Report Layers

These semantic observations are not a separate report section. They are woven into the existing layers:

**Layer 2 (Deep Finding Analysis)**: When reading source code at a finding location, note any implicit invariants or impedance mismatches visible in the surrounding code. Add a "Semantic observations" subsection to the finding if relevant.

**Layer 3 (Execution Flow Risk)**: When tracing execution flows, classify each flow as business logic vs. infrastructure. Note impedance mismatches at module boundaries along the flow. Adjust severity based on business logic classification.

**Closing (Recommended Actions)**: Business logic findings with implicit invariants should be prioritized above infrastructure findings of the same scanner severity. Impedance mismatches should be flagged as architectural risks.

### When NOT to Apply

- Do not force semantic analysis on every finding. Apply only when the code reading naturally reveals one of these patterns.
- Do not apply to low-severity lint findings (style, naming, import ordering).
- Do not apply when the codebase is small (<20 files) — the structural signals are not meaningful.
- Skip business logic classification for pure library/utility repos with no domain logic.
