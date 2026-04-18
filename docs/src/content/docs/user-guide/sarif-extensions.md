---
title: SARIF Extensions
description: codeprobe properties bag schema, GHAS compatibility, and missing-data policy.
sidebar:
  order: 6
---

codeprobe emits SARIF v2.1.0 with extension `properties` bags on every `Result` and `Run` (SARIF spec §3.8). All codeprobe-specific keys are namespaced under `codeprobe.*` to avoid collision with other SARIF producers.

This page is the site-side port of [docs/sarif-extensions.md](https://github.com/theagenticguy/codeprobe/blob/main/docs/sarif-extensions.md). The standalone file stays in place so existing deep links keep resolving.

---

## Why `properties`, not `fingerprints`?

SARIF's `fingerprints` field is used by GitHub Advanced Security (GHAS) to deduplicate results across runs. Writing to `fingerprints` has two failure modes:

1. Legitimate new findings get collapsed with prior runs because their fingerprint hash happens to match.
2. Existing findings "disappear" when their fingerprint shifts (say, a line-number change) and GHAS treats them as resolved.

codeprobe writes to the independent `properties` bag instead. GHAS passes `properties` through unchanged — it is ignored for dedup — and most SARIF viewers render it in the metadata panel.

---

## Per-Result properties

Attached to each `runs[*].results[*].properties` dict. Every key is optional; see [missing-data policy](#missing-data-policy) below.

| Key | Type | Source |
|---|---|---|
| `codeprobe.blast_radius` | int | Upstream dependents from GitNexus impact (`direction: upstream`). Emitted when `.codeprobe/analysis_result.json` has a matching area |
| `codeprobe.churn_rank` | int | 1-indexed rank in hotspots (1 = highest churn). Sourced from `git_hotspots.json` first, falls back to decayed-churn rank from `git_temporal.json` |
| `codeprobe.temporal_fix_density` | float | Share of fix-follow-feat commits (0.0–1.0). From `git_temporal.json` |
| `codeprobe.test_ratio` | float | Share of commits touching a paired test file (0.0–1.0). From `git_temporal.json` |
| `codeprobe.decayed_churn` | float | Σ exp(-age_days / half_life_days) commit weights. From `git_temporal.json` |
| `codeprobe.bus_factor` | int | Contributor-distribution proxy. Lower values = single-owner risk |

---

## Per-Run properties

Attached once to each `runs[*].properties` dict.

| Key | Type | Description |
|---|---|---|
| `codeprobe.enriched_at` | string (ISO 8601, `Z` suffix) | Enrichment pass timestamp |
| `codeprobe.enrichment_version` | string | Schema version (currently `1.0`) |
| `codeprobe.sources` | list[string] | Names of `.codeprobe/*.json` files consumed during enrichment |

---

## Rendered example

A single enriched Result:

```jsonc
{
  "ruleId": "python.lang.security.audit.dangerous-system-call",
  "level": "error",
  "message": { "text": "Use of dangerous system call detected." },
  "locations": [
    {
      "physicalLocation": {
        "artifactLocation": { "uri": "src/pipeline/execute.py" },
        "region": { "startLine": 42, "startColumn": 5 }
      }
    }
  ],
  "properties": {
    "codeprobe.blast_radius": 17,
    "codeprobe.churn_rank": 3,
    "codeprobe.temporal_fix_density": 0.52,
    "codeprobe.test_ratio": 0.78,
    "codeprobe.decayed_churn": 14.327,
    "codeprobe.bus_factor": 2
  }
}
```

And the Run envelope:

```jsonc
{
  "tool": { "driver": { "name": "semgrep" } },
  "results": [/* ... */],
  "properties": {
    "codeprobe.enriched_at": "2026-04-18T14:22:05Z",
    "codeprobe.enrichment_version": "1.0",
    "codeprobe.sources": ["git_temporal.json", "git_hotspots.json", "analysis_result.json"]
  }
}
```

---

## Missing-data policy

Keys are **omitted** when their source data is absent. Consumers must tolerate missing keys and must not treat absence as zero.

- If `.codeprobe/git_temporal.json` is missing, none of `temporal_fix_density`, `test_ratio`, `decayed_churn`, or `bus_factor` appear.
- If a result's file path is not present in the temporal index or hotspots list, the result has no `properties` key at all (not `properties: {}`).
- If no source files exist under `.codeprobe/`, enrichment is a no-op and the Run has no `properties` key either.

Enforcement: `exclude_none=True` in `SarifLog.model_dump_json` plus guard checks in `_build_properties` (see `src/codeprobe/scanners/enrichment.py`).

---

## Schema versioning

`codeprobe.enrichment_version` bumps on any backwards-incompatible schema change. Consumers should check it before parsing. Additions of new optional `codeprobe.*` keys do **not** trigger a version bump.

---

## Data-flow diagram

```mermaid
flowchart LR
  A[scan - 21 scanners] --> B[merge_sarif]
  C[index - git_temporal.json]
  D[index - git_hotspots.json]
  E[index - analysis_result.json]
  B --> F[enrich_with_properties]
  C --> F
  D --> F
  E --> F
  F --> G[.codeprobe/scan.sarif with codeprobe.*]
  G --> H[GHAS / VS Code SARIF / CI consumers]
```

The enrichment pass mutates the `SarifLog` in place and also returns it. If none of the three source files are present, the log is returned unchanged.

---

## Spec reference

SARIF v2.1.0 §3.8 (propertyBag object) permits arbitrary string keys on any reporting-descriptor, result, run, or artifact object. codeprobe uses this extension point exclusively; it does **not** modify any standardized SARIF fields or populate `fingerprints` / `partialFingerprints`.

---

## Source

`src/codeprobe/scanners/enrichment.py` — `enrich_with_properties()`, the main entry point.
`src/codeprobe/models/temporal_loader.py` — `load_temporal_signals()` and `churn_rank_from_signals()`.
