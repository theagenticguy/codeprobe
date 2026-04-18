---
title: Temporal Signals
description: 12 deterministic per-file git signals that drive the verdict engine and SARIF enrichment.
sidebar:
  order: 6
---

`codeprobe index` writes `.codeprobe/git_temporal.json` with 12 deterministic per-file signals. Every signal is computed from `git log`, `git for-each-ref`, and `git rev-list --left-right` subprocesses — no LLM, no `gh` CLI, no network calls.

---

## Why deterministic

CI gates and reviewer recommendations need to be reproducible. An LLM-based churn analyzer that returns "looks risky" on one run and "looks fine" on the next is a liability. Deterministic signals also let the verdict engine short-circuit on thresholds with confidence, and let the SARIF enrichment pass attach stable per-result properties that downstream tools can trust.

Determinism also makes the signals cacheable — re-running on the same git ref produces the same JSON bit-for-bit.

---

## The 12 signals

| # | Signal | Output field | Math / source |
|:-:|---|---|---|
| 1 | Conventional-commit classification | `commit_types` | Regex on commit subjects: `feat`/`fix`/`refactor`/`revert`/`chore`/`docs`/`test`/`ci`/`perf`/`style`/`build` |
| 2 | Fix-follow-feat density | `fix_density` | Share of `fix` commits preceded by a `feat` commit within 48h (Nagappan/Ball heuristic) |
| 3 | Revert detection | `revert_count` | Matches `Revert "subject"` and `This reverts commit <sha>` forms |
| 4 | Bus factor (Gini) | `bus_factor` | Gini coefficient of author commit distribution (numpy). Lower = more concentrated |
| 5 | Co-author count | `coauthor_count` | Distinct `Co-authored-by:` trailer emails |
| 6 | Decayed churn | `decayed_churn` | Σ exp(-age_days / half_life_days), half-life default 90d (CodeScene standard) |
| 7 | Risk keyword hits | `risk_keywords` | Distinct matches of `hotfix|urgent|rollback|broken|oops|fixup|WIP|emergency` |
| 8 | Test-to-code ratio | `test_ratio` | Ratio of commits that also touched a paired test file (language-keyed rules) |
| 9 | Rename history | `rename_history` | `git log --follow --name-status` for tracking cross-rename history |
| 10 | Commit interval gaps | `max_gap_days`, `avg_gap_days` | Gap in days between consecutive commits on the file |
| 11 | Author departure | `top_contributor_email`, `top_contributor_last_seen_days` | Top contributor's last commit age |
| 12 | Branch divergence | `branch_divergence` (log-level) | `git for-each-ref` + `git rev-list --left-right` per remote ref |

Signals 1 through 11 are per-file; signal 12 is one payload-level object keyed by branch.

---

## Output schema

`git_temporal.json` shape:

```jsonc
{
  "generated_at": "2026-04-18T14:22:05Z",
  "decay_half_life_days": 90,
  "base_branch": "main",
  "branch_divergence": {
    "branches": [
      { "ref": "refs/remotes/origin/feat/auth", "ahead": 3, "behind": 1, "overlap_files": ["src/auth.py"] }
    ]
  },
  "files": [
    {
      "path": "src/verdict.py",
      "total_commits": 27,
      "commit_types": { "feat": 4, "fix": 9, "refactor": 6, "test": 3, "chore": 5 },
      "decayed_churn": 14.327,
      "fix_density": 0.52,
      "bus_factor": 2,
      "coauthor_count": 1,
      "revert_count": 0,
      "risk_keywords": ["hotfix"],
      "test_ratio": 0.78,
      "rename_history": [],
      "max_gap_days": 31,
      "avg_gap_days": 4.2,
      "top_contributor_email": "laith@example.com",
      "top_contributor_last_seen_days": 3,
      "last_fix_age_days": 2
    }
  ]
}
```

---

## How signals feed the verdict engine

The verdict engine (`src/codeprobe/verdict.py`) consumes this data via SARIF enrichment and directly:

| Signal | Verdict impact |
|---|---|
| `fix_density` high, `bus_factor` low | `bus_factor` signal at `escalation` severity |
| File appears in top-10 hotspots | `churn_rate` signal at `warning` severity |
| `risk_keywords` present in recent history | Shown in reasoning chain (not a tier driver on its own) |
| `accelerating_risk` trend (from `compute_risk_trends`) | `complexity_spike` signal at `escalation` severity |
| `branch_divergence.note = "no remote fetched"` | Rolled into `heuristic_summary.temporal.branch_divergence_summary` |

The SARIF enricher (`src/codeprobe/scanners/enrichment.py`) also attaches four temporal-derived keys to every Result whose path matches the temporal index:

- `codeprobe.temporal_fix_density`
- `codeprobe.test_ratio`
- `codeprobe.decayed_churn`
- `codeprobe.bus_factor`

See [SARIF extensions](/codeprobe/user-guide/sarif-extensions/).

---

## Tuning

```bash
# Half-life default is 90 days — CodeScene standard. Pass a different value
# via the underlying tool function if you want to customize (not exposed as
# a CLI flag yet).
```

The `compute_temporal_signals()` function in `src/codeprobe/tools/git.py` accepts:

- `base_branch` — for divergence (default `main`)
- `half_life_days` — exponential decay half-life (default 90)
- `since_days` — shared log lookback (default 365)

---

## Performance

On this repository:

| Corpus | Wall clock |
|---|---|
| 520 files, 306 commits (temporal only) | ~20 seconds |
| Co-change for a single file across 100 commits | ~75 ms |

Both numbers are measured on an Apple M3 with warm git index. The co-change path uses exactly two subprocesses per file regardless of history length — one `git log` to collect commit hashes, one `git show` with every hash as argv.

---

## Consumers

| Consumer | How it uses the signals |
|---|---|
| Verdict engine | Threshold checks on `fix_density`, `bus_factor`, `churn_rank`; trend detection via `compute_risk_trends` |
| SARIF enrichment | Attaches 4 per-result + 3 per-run keys |
| MCP `temporal_signals(path)` tool | Returns the raw JSON for any MCP client |
| `heuristic_summary.json` | Aggregate rollup: `file_count`, `avg_bus_factor`, `avg_fix_density`, `revert_count_total`, `branch_divergence_summary` |

---

## Source

`src/codeprobe/tools/git.py` — `compute_temporal_signals()` and the 12 per-signal helpers.
`src/codeprobe/indexer.py::_compute_temporal` — orchestration, error handling, fallback to a stub payload on empty repo / shallow clone.
`src/codeprobe/models/output.py::FileTemporalSignal` — the per-file Pydantic model.
