---
title: SARIF Output
description: Understanding the SARIF v2.1.0 output format and how to view results.
sidebar:
  order: 4
---

codeprobe produces output in the **SARIF v2.1.0** (Static Analysis Results Interchange Format) standard. This is the industry-standard format for static analysis results, supported by GitHub, Azure DevOps, VS Code, and many other tools.

---

## What is SARIF?

SARIF (Static Analysis Results Interchange Format) is an OASIS standard JSON format for expressing the output of static analysis tools. Version 2.1.0 is the current stable release, defined by the [OASIS SARIF TC](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html).

Key concepts:

- **Run** -- One execution of one tool. codeprobe creates one run per scanner.
- **Result** -- A single finding (error, warning, or note) from a scanner.
- **Location** -- Where in the source code the finding was detected.
- **Rule** -- The rule or check that produced the finding.
- **Level** -- Severity: `error`, `warning`, or `note`.

---

## Output structure

codeprobe merges results from all scanners into a single SARIF log:

```json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ruff",
          "version": "0.8.0",
          "rules": [...]
        }
      },
      "results": [
        {
          "ruleId": "E501",
          "level": "warning",
          "message": { "text": "Line too long (120 > 88)" },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": { "uri": "src/main.py" },
                "region": { "startLine": 42, "startColumn": 1 }
              }
            }
          ]
        }
      ]
    },
    {
      "tool": { "driver": { "name": "semgrep" } },
      "results": [...]
    }
  ]
}
```

---

## Default output location

The merged SARIF file is written to:

```
<repo>/.codeprobe/scan.sarif
```

Override with the `--output` flag:

```bash
codeprobe scan . --output results.sarif
```

---

## Viewing SARIF results

### Human-readable summary (default)

```bash
codeprobe scan .
```

Prints a summary table showing finding counts by scanner and severity.

### Raw SARIF to stdout

```bash
codeprobe scan . --format sarif
```

Outputs the full SARIF JSON to stdout, suitable for piping to other tools.

### VS Code SARIF Viewer

Install the [SARIF Viewer extension](https://marketplace.visualstudio.com/items?itemName=MS-SarifVSCode.sarif-viewer) for VS Code:

1. Install the extension from the VS Code marketplace
2. Open `.codeprobe/scan.sarif` in VS Code
3. Browse findings with inline source code annotations

### GitHub Code Scanning

Upload SARIF results to GitHub Code Scanning in your CI workflow:

```yaml
- name: Run codeprobe
  run: codeprobe scan . --output results.sarif

- name: Upload SARIF
  uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: results.sarif
```

This adds findings as annotations directly on pull requests.

---

## Severity levels

| Level | Meaning | Exit code |
|---|---|---|
| `error` | Critical issue that should block the build | 1 |
| `warning` | Issue that should be reviewed | 0 |
| `note` | Informational finding | 0 |

The `scan` command returns exit code 1 if any scanner produces error-level findings, making it suitable as a CI/CD gate.
