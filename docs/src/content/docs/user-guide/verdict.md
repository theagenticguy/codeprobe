---
title: Verdict Engine
description: 5-tier change verdict, signals, exit codes, and CI wiring.
sidebar:
  order: 7
---

`codeprobe verdict` takes a git diff between `base` and `head`, maps changed files to symbols via GitNexus, pulls blast radius from GitNexus impact, cross-references risk profiles and temporal trends, and emits a deterministic 5-tier verdict with a confidence score, reviewer recommendations, GitHub labels, and a markdown PR comment.

No LLM calls. Latency target: under 60 seconds for typical diffs.

---

## The five tiers

| Tier | Exit | Operational meaning |
|---|:---:|---|
| `auto_merge` | 0 | No escalation signals. Fresh index. Small blast radius. Safe to auto-merge |
| `single_review` | 1 | Warnings present or the cached index is stale. One reviewer |
| `dual_review` | 1 | Multiple warnings, cross-community change, or medium blast radius. Two reviewers |
| `expert_review` | 2 | Escalation signals — blast radius > 20, cross-community (3+), accelerating risk trend, bus factor risk |
| `block` | 3 | Blocking signals — critical semgrep finding in changed files, blast radius > 50, explicit risk-profile `block` recommendation |

The `--exit-code` flag makes the process exit with the tier-mapped code instead of 0.

---

## Signal drivers

The engine aggregates signals from five sources:

| Source | Signals |
|---|---|
| GitNexus impact | `blast_radius` (upstream dependents), `cross_community` (span of affected communities) |
| `risk_profile` in `analysis_result.json` | Per-area `review_recommendation` (maps directly to a tier) |
| `semgrep_findings` in `heuristic_summary.json` | `security_finding` — `critical` → block, `high` → escalation |
| `git_temporal.json` + `git_hotspots.json` | `churn_rate`, `bus_factor`, `complexity_spike` |
| `patterns.json` | `pattern_violation` |

### Threshold constants

From `src/codeprobe/verdict.py`:

```python
_BLAST_BLOCK_THRESHOLD = 50
_BLAST_ESCALATION_THRESHOLD = 20
_BLAST_WARNING_THRESHOLD = 5
_CROSS_COMMUNITY_ESCALATION = 3
_FRESHNESS_OUTDATED_HOURS = 168   # 7 days
_FRESHNESS_STALE_HOURS = 48       # 2 days
```

### Tier computation

Starting at `auto_merge`:

1. Any `block` severity signal short-circuits to `block`.
2. Each `escalation` signal pushes one tier up.
3. Two `warning` signals push one tier up (rounded).
4. Risk-area recommendations can drag the tier higher.
5. Outdated index (> 168h) forces at least `single_review`.

The final tier is clamped to the 5-entry tier list.

---

## Output formats

### `--output-format summary` (default)

Human-readable console output with top 5 signals, recommended reviewers, rationale, and blocking reason when applicable.

### `--output-format json`

Full `VerdictResponse` as JSON. Shape:

```jsonc
{
  "verdict": {
    "verdict": "expert_review",
    "confidence": 0.82,
    "files_changed": ["src/auth.py", "tests/test_auth.py"],
    "affected_symbols": ["auth.login", "auth.verify_token"],
    "affected_communities": ["auth", "api"],
    "blast_radius": 27,
    "signals": [
      {
        "signal_type": "blast_radius",
        "severity": "escalation",
        "description": "27 upstream dependents across 2 changed symbols",
        "source": "gitnexus_impact",
        "weight": 0.54
      }
    ],
    "escalation_reasons": ["27 upstream dependents across 2 changed symbols"],
    "reasoning_chain": [
      "1. Diff: 2 files changed (origin/main..HEAD)",
      "2. Blast radius: 27 total upstream dependents",
      "..."
    ],
    "recommended_reviewers": [
      { "identity": "Alice <alice@example.com>", "reason": "recent_contributor", "confidence": 0.9 }
    ],
    "decision_boundary": {
      "current_verdict": "expert_review",
      "next_higher_verdict": "block",
      "distance": 0.41,
      "escalation_triggers": ["Blast radius > 50 would trigger expert_review"],
      "de_escalation_triggers": ["Reducing blast radius by narrowing the change scope"]
    }
  },
  "index_freshness": {
    "last_full_analysis": "2026-04-17T02:14:00Z",
    "commits_since_last_full": 14,
    "freshness": "current",
    "confidence_penalty": 0.0
  },
  "exit_code": 2,
  "should_block": false,
  "review_comment_markdown": "## Codeprobe Verdict: `expert_review`\n...",
  "github_labels": ["high-blast-radius", "cross-cutting"]
}
```

### `--output-format markdown`

A PR-ready comment body. Layout:

```markdown
## Codeprobe Verdict: `expert_review`

**Confidence:** 82% | **Data freshness:** current

**2** files changed | **27** upstream dependents | **2** communities affected

### Signals
- (!!) **blast_radius**: 27 upstream dependents across 2 changed symbols
- (!) **churn_rate**: 1 changed file(s) are top-10 hotspots: src/auth.py

### Why this verdict
- 27 upstream dependents across 2 changed symbols

### Recommended reviewers
- Alice <alice@example.com> (recent_contributor)

### Borderline verdict
This verdict is **41%** of the way to `block`.

To de-escalate:
- Reducing blast radius by narrowing the change scope
- Adding test coverage for changed code paths

---
*Generated by [codeprobe](https://github.com/theagenticguy/codeprobe)*
```

---

## CI wiring

### GitHub Actions

The bundled template at `src/codeprobe/ci/templates/github_actions.yml` wires a `pr-verdict` job that:

1. Checks out with full history
2. Installs uv + python + gitnexus
3. Downloads the latest cached analysis
4. Runs `codeprobe verdict . --base origin/<base_ref> --output-format json --exit-code > verdict.json`
5. Parses `review_comment_markdown` and posts or updates a sticky PR comment
6. Applies `github_labels` to the PR

The job uses `continue-on-error: true` on the verdict step so the comment-and-label steps still run when a non-zero tier is emitted.

### GitLab CI

`src/codeprobe/ci/templates/gitlab_ci.yml` provides the equivalent pipeline with `rules: - if: $CI_PIPELINE_SOURCE == "merge_request_event"`.

---

## Worked examples

### `auto_merge`

```
Diff: 1 file changed (docs/README.md)
Blast radius: 0
Communities: 0 (docs-only, untracked by gitnexus)
Security: clean
Freshness: current

VERDICT: auto_merge (confidence=0.85)
```

Exit code: 0.

### `expert_review`

```
Diff: 3 files (src/auth.py, src/session.py, tests/test_auth.py)
Blast radius: 27 upstream dependents
Communities: auth, api (2 communities)
Top hotspot match: src/auth.py (rank 3)
Freshness: stale (72h old)

Signals:
  escalation  blast_radius      27 upstream dependents
  warning     churn_rate        1 changed file in top-10 hotspots
  warning     cross_community   spans 2 communities

VERDICT: expert_review (confidence=0.72)
```

Exit code (with `--exit-code`): 2.

### `block`

```
Diff: 2 files (src/payments.py, tests/test_payments.py)
Semgrep (critical): 1 finding in heuristic_summary.json
Blast radius: 14
Freshness: current

Signals:
  block      security_finding  Repository has 1 critical semgrep finding — changed files may be affected

VERDICT: block (confidence=0.90)
Labels: blocked, needs-security-review
```

Exit code: 3.

---

## The snapshot sidechannel

With `--snapshot` (default on), the verdict command persists a `RiskSnapshot` to `.codeprobe/history/risk_{timestamp}.json` after computing the verdict. This sidechannel feeds `compute_risk_trends()` so subsequent verdicts can detect accelerating risk trends.

Disable for ephemeral CI runs with `--no-snapshot`.

---

## Source

`src/codeprobe/verdict.py` implements the engine. `src/codeprobe/temporal.py` owns the snapshot / trend sidechannel. Models live in `src/codeprobe/models/output.py` (`ChangeVerdict`, `VerdictSignal`, `VerdictResponse`, `ReviewerRecommendation`, `DecisionBoundary`, `IndexFreshness`, `RiskSnapshot`, `TemporalRiskProfile`).
