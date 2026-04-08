---
name: interpret
description: "Interpret existing codeprobe scan results. Use when user says 'interpret scan', 'explain findings', 'what did the scan find', 'scan report', 'show scan results', 'analyze SARIF', or 'explain the errors'."
---

Interpret existing codeprobe scan results from `.codeprobe/scan.sarif`.

## Steps

1. Read `.codeprobe/scan.sarif` for SARIF findings
2. If available, read `.codeprobe/heuristic_summary.json` for enriched context
3. Load the interpret skill to analyze and present findings
4. Generate a structured markdown report with dashboard, critical findings, risk hotspots, and actions
