---
title: Scanner Catalog
description: All 19 scanners with language support, categories, and install commands.
sidebar:
  order: 2
---

codeprobe ships with 19 scanners organized into 8 categories. Scanners are automatically selected based on your project's detected languages, frameworks, and IaC types.

---

## Scanner table

| Scanner | Category | Languages | IaC Types | SARIF Native | Install Command |
|---|---|---|---|---|---|
| **ruff** | lint | Python | -- | Yes | `uvx ruff` |
| **ty** | typecheck | Python | -- | No | `uvx ty` |
| **bandit** | sast | Python | -- | Yes | `uv run bandit` |
| **vulture** | dead-code | Python | -- | No | `uvx vulture` |
| **radon** | complexity | Python | -- | No | `uvx radon` |
| **semgrep** | sast | All | -- | Yes | `semgrep` |
| **betterleaks** | secrets | All | -- | Yes | `betterleaks` |
| **osv** | deps | All | -- | Yes | `osv-scanner` |
| **gitnexus** | graph | All | -- | No | `gitnexus` |
| **biome** | lint | TypeScript | -- | No | `npx @biomejs/biome` |
| **tsc** | typecheck | TypeScript | -- | No | `npx tsc` |
| **checkov** | sast | -- | Terraform, CloudFormation, Docker, Kubernetes | Yes | `checkov` |
| **tflint** | lint | -- | Terraform | Yes | `tflint` |
| **hadolint** | lint | -- | Docker | Yes | `hadolint` |
| **trivy** | sast | -- | Terraform, Docker, Kubernetes | Yes | `trivy` |
| **grype** | deps | All | -- | Yes | `grype` |
| **pip_audit** | deps | Python | -- | No | `uvx pip-audit` |
| **npm_audit** | deps | TypeScript | -- | No | `npm` |
| **clamav** | sast | All | -- | No | `clamscan` |

---

## Categories

### Lint

Checks code style, formatting, and common mistakes. Scanners: **ruff** (Python), **biome** (TypeScript), **tflint** (Terraform), **hadolint** (Docker).

### Typecheck

Static type analysis. Scanners: **ty** (Python), **tsc** (TypeScript).

### SAST (Static Application Security Testing)

Security vulnerability pattern matching. Scanners: **semgrep** (all languages), **bandit** (Python), **checkov** (IaC), **trivy** (IaC/containers), **clamav** (malware).

### Secrets

Secret and credential detection. Scanner: **betterleaks**.

### Deps (Dependency Auditing)

Known vulnerability scanning in dependencies. Scanners: **osv** (all), **grype** (all), **pip_audit** (Python), **npm_audit** (TypeScript).

### Complexity

Cyclomatic complexity analysis. Scanner: **radon** (Python).

### Dead Code

Unused code detection. Scanner: **vulture** (Python).

### Graph

Structural code graph analysis. Scanner: **gitnexus** (all languages).

---

## Scanner selection

Scanners are selected automatically based on your project profile. The selection logic:

1. **Cross-language scanners** (empty language set) always match: semgrep, betterleaks, osv, gitnexus, grype, clamav.
2. **Language-specific scanners** match when the project contains that language.
3. **IaC scanners** match when the project contains matching IaC types.
4. Override with `--scanners` on the CLI or `scanners.explicit` in `.codeprobe.toml`.

### SARIF output

Scanners marked "SARIF Native: Yes" produce SARIF output directly. Others have their output converted to SARIF by codeprobe. The final output is a single merged SARIF v2.1.0 report with one `run` entry per scanner.

---

## Checking availability

Run `codeprobe check` to see which scanner CLIs are installed:

```bash
codeprobe check
```

Missing optional scanners are skipped during scan runs. Only core tools (ripgrep, gitnexus, repomix, npx) are required.
