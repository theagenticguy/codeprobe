# codeprobe SARIF Extensions

codeprobe emits SARIF v2.1.0 with extension `properties` bags on `Result` and
`Run` objects (SARIF spec §3.8). All codeprobe-specific keys are namespaced
under `codeprobe.*` to avoid collision with other SARIF producers.

## Why not `fingerprints`?

SARIF's `fingerprints` field is used by GitHub Advanced Security (GHAS) for
result deduplication. Writing to it can cause legitimate new findings to be
collapsed with prior runs, or existing findings to "disappear" when their
fingerprint values shift. codeprobe enrichment instead writes to the
independent `properties` bag, which GHAS passes through unchanged (it is
ignored for dedup) and which most SARIF viewers render in the metadata panel.

## Per-Result properties

Attached to each `runs[*].results[*].properties` dict.

| Key | Type | Description |
|---|---|---|
| `codeprobe.blast_radius` | int | Upstream dependents from GitNexus impact analysis (`direction: upstream`). Emitted when `.codeprobe/analysis_result.json` has a matching area. |
| `codeprobe.churn_rank` | int | 1-indexed rank in the hotspots list (1 = highest churn). Sourced from `.codeprobe/git_hotspots.json` first; falls back to decayed-churn rank from `git_temporal.json`. |
| `codeprobe.temporal_fix_density` | float | Ratio of fix-follow-feat commits (0.0-1.0). From `git_temporal.json`. |
| `codeprobe.test_ratio` | float | Ratio of commits touching a paired test file (0.0-1.0). From `git_temporal.json`. |
| `codeprobe.decayed_churn` | float | Sum of `exp(-age_days/half_life_days)` commit weights. From `git_temporal.json`. |
| `codeprobe.bus_factor` | int | Contributor-distribution proxy; lower values indicate single-owner risk. From `git_temporal.json`. |

## Per-Run properties

Attached once to each `runs[*].properties` dict.

| Key | Type | Description |
|---|---|---|
| `codeprobe.enriched_at` | string (ISO 8601, `Z` suffix) | Timestamp of the enrichment pass. |
| `codeprobe.enrichment_version` | string | Schema version (currently `1.0`). |
| `codeprobe.sources` | list[string] | Names of `.codeprobe/*.json` files consumed during enrichment. |

## Missing-data policy

Keys are omitted when their source data is absent. Downstream consumers must
tolerate missing keys and MUST NOT treat absence as zero. In particular:

- If `.codeprobe/git_temporal.json` is missing, none of the temporal-derived
  keys (`temporal_fix_density`, `test_ratio`, `decayed_churn`, `bus_factor`)
  appear on any result.
- If a result's file path is not present in the temporal index or hotspots
  list, the result has no `properties` key at all (rather than `properties: {}`).
- If no source files exist under `.codeprobe/`, enrichment is a no-op and
  the Run also has no `properties` key.

This is enforced by `exclude_none=True` in `SarifLog.model_dump_json`, plus
guard checks in `_build_properties`.

## Schema versioning

`codeprobe.enrichment_version` is bumped on any backwards-incompatible change
to this schema. Consumers should check it before parsing. Additions of new
optional `codeprobe.*` keys do NOT trigger a version bump.

## Spec reference

SARIF v2.1.0 §3.8 (propertyBag object) permits arbitrary string keys on any
reporting-descriptor, result, run, or artifact object. codeprobe uses this
extension point exclusively; it does NOT modify any standardized SARIF
fields or populate `fingerprints` / `partialFingerprints`.
