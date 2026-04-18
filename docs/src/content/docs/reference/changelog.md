---
title: Changelog
description: Release history. Mirrors CHANGELOG.md in the repo.
sidebar:
  order: 5
---

Mirror of [CHANGELOG.md](https://github.com/theagenticguy/codeprobe/blob/main/CHANGELOG.md). For the full commit-level history see [GitHub Releases](https://github.com/theagenticguy/codeprobe/releases).

---

## v3.2.0 (2026-04-18)

### Feat

- **cli**: add `codeprobe verdict` command — 5-tier deterministic change verdict with tier-mapped exit codes, markdown PR comments, reviewer recommendations, and GitHub labels
- **mcp**: add `codeprobe mcp serve` command + FastMCP 3.2.4 server exposing 7 read-only tools over stdio or HTTP
- **git**: add 12 deterministic temporal signals — `.codeprobe/git_temporal.json` with fix density, bus factor (Gini), decayed churn, test ratio, revert detection, co-authors, rename history, commit interval gaps, author departure, risk keywords, conventional-commit classification, branch divergence
- **sarif**: add codeprobe properties extension on Result and Run — per-result `blast_radius`, `churn_rank`, `temporal_fix_density`, `test_ratio`, `decayed_churn`, `bus_factor`; per-run `enriched_at`, `enrichment_version`, `sources`
- **scanners**: add OpenAPI / Swagger scanner via Spectral 6.15.0 — new `api` category, `ProjectProfile.contracts` field
- **scanners**: add docker-compose scanner via Checkov with `yaml,secrets` frameworks — emits `checkov-docker-compose` as a distinct Run
- **gitnexus**: uptake v1.6.2 with Docker sidecar (`src/codeprobe/ci/templates/gitnexus-sidecar.Dockerfile`) and auto-reindex PostToolUse hook
- **cli**: switch `--scanners` to cyclopts-native `list[str]` repeated flag (breaking: comma-separated form no longer works)
- **mise**: add `plugin:version-check` and `bootstrap:verify` tasks; both gate the default `check` aggregate

### Fix

- **perf**: fix O(N) subprocess fanout in co-change computation — single `git show` with all hashes as argv
- Remove orphaned `shell_tool.py` and its test
- Align plugin version to 1.1.1 across `plugin.json` and `marketplace.json`

### Docs

- Normalize SKILL.md frontmatter across all 6 skills with Acceptance sections
- Add `docs/mcp.md` and `docs/sarif-extensions.md`

### Tests

- Add skill-definition validation harness (`mise run test:skills`)
- Address validation-pass code review findings

---

## v3.1.1 (2026-04-06)

### Fix

- Resolve MCP tool loading in swarm agents

---

## v3.1.0 (2026-04-06)

### Feat

- Add framework detection to heuristic summary

---

## v3.0.0 (2026-04-06)

### Fix

- **ci**: align SARIF categories between security and rescan workflows
- Remove cairosvg dep (LGPL-3.0 blocked by license check)

### Docs

- Revamp documentation for v10 coordinator architecture

---

## v2.0.0 (2026-04-06)

### Feat

- Shift-left security hardening with betterleaks migration

### Fix

- Betterleaks CI install checksum verification

---

## v1.0.0 (2026-04-06)

### Feat

- Add change verdict engine, temporal risk intelligence, and CI/CD integration
- Replace custom code intelligence with GitNexus MCP

### Fix

- Address CodeQL findings (implicit concat, unused var, empty except)
- **ci**: remove defunct ui/pnpm setup from test job

---

## v0.3.2 (2026-04-04)

### Fix

- **ci**: restore `ty: ignore` directives and set private-repository for SLSA

---

## v0.3.1 (2026-04-04)

### Fix

- Use grype `outputs.cmd` path and remove unused `ty: ignore` directives

---

## v0.3.0 (2026-04-03)

### Feat

- Add grype, SLSA provenance, rescan-on-advisory, and SBOM enhancements

### Fix

- Harden shift-left security and resolve ACAT findings

---

## v0.2.1 (2026-03-31)

### Fix

- Wire team swarm timeouts to config and scale with analysis mode

---

## v0.2.0 (2026-03-31)

### Feat

- Increase Bedrock retry to 10 attempts with adaptive mode

---

## v0.1.0 (2026-03-30)

### Feat

- Reset versioning to v0.1.0 (fresh start from former v10.2.0)
