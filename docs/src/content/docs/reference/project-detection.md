---
title: Project Detection
description: How codeprobe auto-detects languages, frameworks, IaC types, API contracts, and source directories.
sidebar:
  order: 4
---

`detect_project()` in `src/codeprobe/detect.py` walks the repo and returns a `ProjectProfile`. The profile drives scanner selection through the `ScannerSpec` catalog.

---

## `ProjectProfile` fields

```json
{
  "languages": ["python", "typescript"],
  "frameworks": ["fastapi", "pydantic", "pytest", "react"],
  "iac_types": ["docker", "kubernetes"],
  "contracts": ["openapi"],
  "manifest_files": ["pyproject.toml", "package.json"],
  "src_dirs": {
    "src": "python",
    "frontend/src": "typescript"
  }
}
```

| Field | Populated by |
|---|---|
| `languages` | File-extension scan |
| `frameworks` | Manifest parsing (npm, pyproject.toml, requirements.txt) |
| `iac_types` | Marker files + YAML heuristics |
| `contracts` | OpenAPI / Swagger file discovery (v3.2.0+) |
| `manifest_files` | Root-level manifest presence |
| `src_dirs` | Well-known directory probing |

---

## 1. Manifest file scanning

Root-level files checked:

| File | Ecosystem |
|---|---|
| `pyproject.toml` | Python |
| `package.json` | Node.js / TypeScript |
| `Cargo.toml` | Rust |
| `go.mod` | Go |
| `pom.xml` | Java (Maven) |
| `build.gradle` | Java (Gradle) |
| `build.gradle.kts` | Kotlin (Gradle) |
| `Gemfile` | Ruby |
| `requirements.txt` | Python (legacy) |
| `setup.cfg` | Python (legacy) |
| `setup.py` | Python (legacy) |

---

## 2. Language detection from file extensions

```
.py  → python
.ts  .tsx  → typescript
.js  .jsx  → javascript
.go  → go
.rs  → rust
.java → java
.rb  → ruby
.tf  → terraform
.hcl → hcl
```

Skipped directories: `.git`, `node_modules`, `__pycache__`, `.venv`, `venv`, `.tox`, `dist`, `build`, `.codeprobe`.

---

## 3. Framework detection

**npm** (from `package.json` dependencies, devDependencies, peerDependencies):

| Framework | Marker packages |
|---|---|
| react | `react`, `react-dom` |
| next | `next` |
| vue | `vue` |
| angular | `@angular/core` |
| express | `express` |
| fastify | `fastify` |
| playwright | `playwright`, `@playwright/test` |
| cypress | `cypress` |
| vitest | `vitest` |

**Python** (from `pyproject.toml` PEP 621 `dependencies`, `optional-dependencies`, PEP 735 `dependency-groups`, or `requirements.txt`):

| Framework | Marker packages |
|---|---|
| fastapi | `fastapi` |
| django | `django` |
| flask | `flask` |
| pytest | `pytest` |
| strands | `strands-agents` |
| boto3 | `boto3` |
| sqlalchemy | `sqlalchemy` |
| pydantic | `pydantic` |
| langchain | `langchain` |

---

## 4. IaC detection

| Marker | IaC type | Note |
|---|---|---|
| `Dockerfile` | docker | -- |
| `docker-compose.yml` / `.yaml` | docker | -- |
| `cdk.json` | cdk | -- |
| `template.yaml` / `.yml` | cloudformation | Only if file contains `AWSTemplateFormatVersion` |
| `Chart.yaml` / `.yml` | helm | -- |
| `*.tf` files | terraform | Also implied by `.tf` extension detection |
| YAML with `apiVersion:` + `kind:` | kubernetes | Samples up to 20 YAML files at root |

---

## 5. API contract detection

New in v3.2.0. Added a `contracts` list to `ProjectProfile` populated by `tools.openapi_discovery.detect_contract_types()`:

- `openapi` — file has `openapi:` at root (OpenAPI 3.x)
- `swagger` — file has `swagger:` at root (Swagger 2.0)

Scans repo root, `docs/`, and `api/`. Contract-specific scanners like `openapi` (Spectral) match only when this list overlaps their declared contracts.

---

## 6. Source directory discovery

Probes the candidates below and infers dominant language from a 50-file sample:

```
src, lib, app, frontend/src, backend/src, packages, cmd, internal, pkg
```

Returns `{"src": "python", "frontend/src": "typescript"}` keyed by directory, valued by language.

---

## Running detection

```bash
codeprobe detect .           # print ProjectProfile JSON to stdout
codeprobe init .             # generate .codeprobe.toml from the profile
```

Source: `src/codeprobe/detect.py`.
