---
title: SARIF Output
description: Merged SARIF v2.1.0 format, default output path, and viewer integration.
sidebar:
  order: 5
---

codeprobe produces output in SARIF v2.1.0 (Static Analysis Results Interchange Format), the [OASIS standard](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) supported by GitHub Advanced Security, Azure DevOps, VS Code, and others.

For the codeprobe-specific `properties` bag that sits on top of standard SARIF, see [SARIF extensions](/codeprobe/user-guide/sarif-extensions/).

---

## Output structure

codeprobe merges per-scanner results into a single `SarifLog`, one `Run` per scanner:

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
          ],
          "properties": {
            "codeprobe.churn_rank": 3,
            "codeprobe.decayed_churn": 12.4,
            "codeprobe.bus_factor": 2
          }
        }
      ],
      "properties": {
        "codeprobe.enriched_at": "2026-04-18T14:22:05Z",
        "codeprobe.enrichment_version": "1.0",
        "codeprobe.sources": ["git_temporal.json", "git_hotspots.json"]
      }
    },
    {
      "tool": { "driver": { "name": "semgrep" } },
      "results": [...]
    }
  ]
}
```

---

## Default output path

```
<repo>/.codeprobe/scan.sarif
```

Override with `--output`:

```bash
codeprobe scan . --output results.sarif
```

---

## Viewing results

### Rich summary (default)

```bash
codeprobe scan .
```

Per-scanner counts with rich colorization.

### Raw SARIF to stdout

```bash
codeprobe scan . --format sarif
```

Suitable for piping into `jq` or other SARIF-consuming tools:

```bash
codeprobe scan . --format sarif | jq '.runs[].tool.driver.name'
```

### VS Code SARIF Viewer

Install the [SARIF Viewer extension](https://marketplace.visualstudio.com/items?itemName=MS-SarifVSCode.sarif-viewer), then open `.codeprobe/scan.sarif`. Findings appear inline with source.

### GitHub Advanced Security

Upload from CI:

```yaml
- name: Run codeprobe
  run: codeprobe scan . --output results.sarif

- name: Upload SARIF
  uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: results.sarif
```

Findings land on the Security tab and annotate changed files in pull requests.

The codeprobe-added `properties` keys do not affect GHAS deduplication. Dedup runs on `fingerprints`, which codeprobe deliberately does not populate. See [SARIF extensions](/codeprobe/user-guide/sarif-extensions/) for the rationale.

---

## Severity levels

| Level | Meaning | Exit code impact |
|---|---|---|
| `error` | Critical — block the build | 1 |
| `warning` | Review recommended | 0 |
| `note` | Informational | 0 |

`codeprobe scan` exits with 1 if any scanner produces at least one error-level result. Use `codeprobe verdict . --exit-code` for tier-mapped gating (0/1/2/3) instead of the simple error/no-error split.
