---
title: Scanner Catalog
description: All 21 scanners with language support, categories, and install commands.
sidebar:
  order: 4
---

codeprobe ships 21 scanners organized into nine categories. Selection is driven by the detected project profile against the `ScannerSpec` catalog in `src/codeprobe/scanners/catalog.py`.

---

## Scanner table

| Scanner | Category | Languages | IaC / Contracts | SARIF Native | Install |
|---|---|---|---|:---:|---|
| **ruff** | lint | python | -- | Yes | `uvx ruff` |
| **ty** | typecheck | python | -- | -- | `uvx ty` |
| **bandit** | sast | python | -- | Yes | `uv run bandit` |
| **vulture** | dead-code | python | -- | -- | `uvx vulture` |
| **radon** | complexity | python | -- | -- | `uvx radon` |
| **pip_audit** | deps | python | -- | -- | `uvx pip-audit` |
| **biome** | lint | typescript | -- | -- | `npx @biomejs/biome` |
| **tsc** | typecheck | typescript | -- | -- | `npx tsc` |
| **npm_audit** | deps | typescript | -- | -- | `npm` |
| **semgrep** | sast | all | -- | Yes | `semgrep` |
| **betterleaks** | secrets | all | -- | Yes | `betterleaks` |
| **osv** | deps | all | -- | Yes | `osv-scanner` |
| **grype** | deps | all | -- | Yes | `grype` |
| **clamav** | sast | all | -- | -- | `clamscan` |
| **gitnexus** | graph | all | -- | -- | `gitnexus` |
| **checkov** | sast | -- | terraform, cloudformation, docker, kubernetes | Yes | `checkov` |
| **docker_compose** | sast | -- | docker | Yes | `checkov` |
| **tflint** | lint | -- | terraform | Yes | `tflint` |
| **hadolint** | lint | -- | docker | Yes | `hadolint` |
| **trivy** | sast | -- | terraform, docker, kubernetes | Yes | `trivy` |
| **openapi** | api | -- | openapi, swagger | Yes | `npx @stoplight/spectral-cli` |

Scanners marked "SARIF Native: Yes" emit SARIF directly. Others have their output converted by codeprobe before merge.

---

## By category

### Lint — `ruff`, `biome`, `tflint`, `hadolint`

Code style, formatting, and common mistakes. Ruff replaces flake8 / isort / pydocstyle; Biome replaces ESLint + Prettier for JS/TS.

### Typecheck — `ty`, `tsc`

Static type analysis. `ty` is Astral's Rust-based Python type checker; `tsc` is TypeScript's native checker. Neither emits SARIF natively — output is converted by codeprobe.

### SAST — `semgrep`, `bandit`, `checkov`, `docker_compose`, `trivy`, `clamav`

Static application security testing. `semgrep` runs the auto config plus OWASP Top Ten. `bandit` is Python-specific. `checkov` covers Terraform / CloudFormation / Docker / Kubernetes. `docker_compose` wraps Checkov with the `yaml,secrets` frameworks (see note below). `trivy` scans filesystem + image deps. `clamav` scans for known malware signatures.

### Secrets — `betterleaks`

Git-aware secret detection. Runs on staged files in the pre-commit hook and on the full repo in pre-push.

### Dependency audit — `osv`, `grype`, `pip_audit`, `npm_audit`

Known-vulnerability scanning. `osv` uses the OSV database directly. `grype` scans an SBOM produced by `syft`. `pip_audit` and `npm_audit` use their ecosystem-native APIs.

### Complexity — `radon`

Cyclomatic complexity for Python. Output is converted to SARIF with function-level `startLine`/`endLine` regions.

### Dead code — `vulture`

Unused Python code detection, minimum confidence 80.

### Graph — `gitnexus`

Structural knowledge graph (Tree-sitter parsing, symbols, communities). Required for the verdict engine's blast-radius computation.

### API contracts — `openapi`

OpenAPI 3.x and Swagger 2.0 linting via Spectral 6.15.0 with native `--format sarif`. Triggered when `detect_project()` finds an OpenAPI (`openapi:` key) or Swagger (`swagger:` key) document in the repo root, `docs/`, or `api/`.

---

## Notes on the new scanners

### `openapi` (Spectral)

Added in v3.2.0. Wraps `npx @stoplight/spectral-cli` pinned via mise. The `ProjectProfile.contracts` field drives selection — a repo without an OpenAPI or Swagger document never runs Spectral.

### `docker_compose` (Checkov)

Added in v3.2.0. Wraps Checkov with `--framework yaml,secrets`. The `docker_compose` framework name is invalid in Checkov despite the naming — `yaml,secrets` is the supported combination. Emits `checkov-docker-compose` as a distinct SARIF Run so consumers can distinguish it from the general-purpose `checkov` scanner.

---

## Selection logic

`_matches_profile()` in `src/codeprobe/scanners/catalog.py` decides whether each scanner applies to a profile:

1. **Contract-specific** (`openapi`): matches only if `profile.contracts` overlaps the scanner's declared contracts.
2. **Cross-language** (empty `languages`, empty `iac_types`): always matches — `semgrep`, `betterleaks`, `osv`, `grype`, `clamav`, `gitnexus`.
3. **Language-specific**: matches on language overlap.
4. **IaC-specific**: matches on IaC-type overlap.

Override via `--scanners NAME` (repeated) on the CLI or via `scanners.explicit` / `disabled` / `extra` in `.codeprobe.toml`. See [configuration](/codeprobe/getting-started/configuration/).

---

## Verifying availability

```bash
codeprobe check
```

Groups tools by core (required) and optional. Missing optional scanners are skipped during `codeprobe scan` — the run continues and the final SARIF merely omits that tool's Run.
