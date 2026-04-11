---
name: probe
description: "Run codeprobe scan and interpret results in one shot. Use when the user says 'probe', 'scan and explain', 'check my code', 'what issues does my code have', 'run static analysis', or 'find bugs'."
allowed-tools: Bash Read Grep Glob
---

Run a full codeprobe scan on the current repository and interpret the results.

## Steps

1. Run `uv run codeprobe scan .` to produce SARIF output at `.codeprobe/scan.sarif`
2. Load the interpret skill to analyze and explain the findings
3. Present a structured report with findings, risk hotspots, and recommended actions

## Notes

- If the scan fails, run `uv run codeprobe check` first to verify tool availability
- To scan only specific scanners, use `uv run codeprobe scan . --scanners ruff,ty,semgrep`
- The SARIF file is written to `.codeprobe/scan.sarif` by default
- If `.codeprobe/heuristic_summary.json` exists (from `codeprobe index`), the interpretation will be richer
