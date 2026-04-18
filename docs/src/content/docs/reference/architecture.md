---
title: Architecture
description: The three-layer pipeline, scanner catalog model, properties bag lifecycle.
sidebar:
  order: 2
---

codeprobe is three layers stacked on a shared scanner catalog and SARIF spine. Each layer is independently runnable and independently cacheable.

---

## Three-layer pipeline

```mermaid
flowchart LR
  subgraph Scan
    A[21 language/IaC/API scanners]
    B[merge_sarif]
    A --> B
  end
  subgraph Signals
    C[git history]
    D[temporal.py + indexer.py]
    C --> D
  end
  subgraph Decide
    E[verdict.compute_verdict]
    F[temporal.persist_risk_snapshot]
    E --> F
  end
  B --> G[.codeprobe/scan.sarif]
  D --> H[.codeprobe/git_temporal.json]
  G --> I[SARIF enrichment]
  H --> I
  I --> E
  E --> J[VerdictResponse]
```

| Layer | Entry point | Inputs | Outputs |
|---|---|---|---|
| Scan | `codeprobe scan` | Repo root, `ScannerSpec` catalog, optional `.codeprobe.toml` | `.codeprobe/scan.sarif` |
| Signals | `codeprobe index` | `git log`, `git for-each-ref`, GitNexus | `git_temporal.json`, `git_hotspots.json`, `heuristic_summary.json`, `.gitnexus/` |
| Decide | `codeprobe verdict` | `git diff`, SARIF, temporal signals, risk profile | `VerdictResponse`, risk snapshot |

The MCP server (`codeprobe mcp serve`) exposes each layer as an independent tool so AI assistants call the same pipeline the CLI runs.

---

## Scanner catalog model

```mermaid
flowchart LR
  A[ProjectProfile] --> B[select_scanners]
  C[SCANNER_CATALOG dict - 21 entries] --> B
  D[scanners.explicit / disabled / extra] --> B
  B --> E[list of ScannerSpec]
  E --> F[scanners.runner.run_all_scanners]
  F --> G[per-scanner SarifLog]
  G --> H[merge_sarif - one Run per scanner]
  H --> I[enrich_with_properties]
  I --> J[.codeprobe/scan.sarif]
```

`ScannerSpec` is the declarative dataclass in `src/codeprobe/scanners/catalog.py`:

```python
@dataclass(frozen=True)
class ScannerSpec:
    name: str
    module: str
    languages: frozenset[str]
    iac_types: frozenset[str]
    needs_src_dir: bool
    sarif_native: bool
    install_cmd: str
    category: str
    contracts: frozenset[str] = frozenset()
    pre_commit_cmd: str | None = None
    pre_commit_glob: str | None = None
    pre_commit_stage_fixed: bool = False
    pre_push_cmd: str | None = None
```

`_matches_profile()` applies four match rules in order: contract-specific scanners match only when `profile.contracts` overlaps, cross-language scanners (empty languages + iac) always match, language-specific scanners match on language overlap, and IaC-specific scanners match on IaC-type overlap.

The same `ScannerSpec` powers hook composition — the `HookComposer` reads `pre_commit_cmd` / `pre_push_cmd` to render `lefthook.yml`. Scanner metadata lives in one place.

---

## SARIF properties lifecycle

```mermaid
flowchart LR
  A[Scanner runs] -->|native SARIF or converted| B[per-scanner SarifLog]
  B --> C[merge_sarif]
  C --> D[enrich_with_properties]
  E[git_temporal.json] --> D
  F[git_hotspots.json] --> D
  G[analysis_result.json] --> D
  D --> H[scan.sarif]
  H --> I[GitHub Advanced Security]
  H --> J[VS Code SARIF viewer]
  H --> K[verdict engine]
```

1. **Emit** — Each scanner module returns a per-tool `SarifLog`. Native SARIF tools hand back parsed output; non-native tools (ty, vulture, radon, tsc, biome, npm_audit, pip_audit) have their output converted by a scanner-specific adapter.
2. **Merge** — `merge_sarif()` combines per-scanner logs into a single `SarifLog` with one `Run` per scanner.
3. **Enrich** — `enrich_with_properties()` walks each Result, resolves the physical-location URI, and attaches codeprobe namespaced keys when the corresponding source data exists in `.codeprobe/`. See [SARIF extensions](/codeprobe/user-guide/sarif-extensions/).
4. **Consume** — GitHub Advanced Security renders findings on PRs; the verdict engine re-reads the SARIF to match results against changed files; agents via MCP receive the enriched JSON directly.

---

## Where MCP fits

```mermaid
flowchart LR
  A[Claude Code / Desktop / Cursor / custom agent] -- stdio or HTTP --> B[codeprobe mcp serve]
  B --> C[scan]
  B --> D[verdict]
  B --> E[detect]
  B --> F[check]
  B --> G[temporal_signals]
  B --> H[list_scanners]
  B --> I[index_status]
  C --> J[run_all_scanners]
  D --> K[compute_verdict]
  E --> L[detect_project]
  G --> M[.codeprobe/git_temporal.json]
  I --> N[.codeprobe/heuristic_summary.json]
```

The MCP server embeds the same deterministic pipeline the CLI runs — there is no separate logic path to maintain. Every tool is read-only, and every tool returns a JSON-serializable dict or `{"error": "..."}`. See [MCP server](/codeprobe/user-guide/mcp-server/).

---

## Where CI fits

Two templates ship in `src/codeprobe/ci/templates/`:

- `github_actions.yml` — nightly full analysis (1am UTC), weekly deep analysis (Sunday 3am UTC), on-merge incremental index, PR verdict with markdown comment + label application.
- `gitlab_ci.yml` — equivalent pipeline with `rules: - if: $CI_PIPELINE_SOURCE == "merge_request_event"`.

Both templates:

1. Pin `GITNEXUS_VERSION` to `1.6.2` to align with `mise.toml` and the sidecar Dockerfile (`src/codeprobe/ci/templates/gitnexus-sidecar.Dockerfile`).
2. Download the latest cached analysis artifact (`continue-on-error: true`) so PR jobs fail open when the cache is cold.
3. Run `codeprobe verdict . --base origin/<base_ref> --output-format json --exit-code` and parse `review_comment_markdown` for the PR comment.
4. Apply `github_labels` from the verdict output via the Octokit REST API.

---

## Key source locations

| Path | Purpose |
|---|---|
| `src/codeprobe/cli.py` | cyclopts CLI entry point, including `verdict`, `mcp serve`, `bootstrap` |
| `src/codeprobe/scanners/catalog.py` | `ScannerSpec` + `SCANNER_CATALOG` + `select_scanners` + `_matches_profile` |
| `src/codeprobe/scanners/runner.py` | Imports each scanner module, runs it, collects SARIF |
| `src/codeprobe/scanners/enrichment.py` | `enrich_with_properties` — the codeprobe properties bag pass |
| `src/codeprobe/sarif.py` | SARIF v2.1.0 Pydantic models + `merge_sarif` + `write_sarif` |
| `src/codeprobe/indexer.py` | 16-step index pipeline (manifest, langs, GitNexus, git, temporal, repomix, BM25, scanners, summary) |
| `src/codeprobe/tools/git.py` | `compute_temporal_signals` + 12 per-signal helpers |
| `src/codeprobe/verdict.py` | 5-tier verdict engine, tier computation, labels, markdown comment |
| `src/codeprobe/temporal.py` | Risk snapshots + `compute_risk_trends` |
| `src/codeprobe/detect.py` | `detect_project` — 6-phase auto-detection |
| `src/codeprobe/mcp/server.py` | FastMCP server — 7 `@mcp.tool` functions |
| `src/codeprobe/bootstrap/` | 6-stage bootstrap pipeline |
| `src/codeprobe/ci/` | CI template rendering + templates |

---

## Determinism guarantee

The core pipeline makes zero LLM calls. Every signal is a function of `git` state, file content, and scanner output. Two invocations on the same ref with the same `.codeprobe.toml` produce bit-identical artifacts.

The Claude Code plugin layer — skills and agents — is the only layer that calls an LLM, and it does so through Claude Code's own boundary, not through codeprobe's core.
