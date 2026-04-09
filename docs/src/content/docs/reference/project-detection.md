---
title: Project Detection
description: How codeprobe auto-detects project type for scanner selection.
sidebar:
  order: 3
---

codeprobe auto-detects your project's languages, frameworks, IaC types, manifest files, and source directories. This profile drives automatic scanner selection.

---

## Detection pipeline

The `detect_project()` function runs five detection phases in order:

### 1. Manifest file scanning

Checks for well-known build/manifest files at the repository root:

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

### 2. Language detection from file extensions

Walks the repository (skipping non-source directories) and maps file extensions to languages:

| Extension | Language |
|---|---|
| `.py` | python |
| `.ts`, `.tsx` | typescript |
| `.js`, `.jsx` | javascript |
| `.go` | go |
| `.rs` | rust |
| `.java` | java |
| `.rb` | ruby |
| `.tf` | terraform |
| `.hcl` | hcl |

**Skipped directories:** `.git`, `node_modules`, `__pycache__`, `.venv`, `venv`, `.tox`, `dist`, `build`, `.codeprobe`

### 3. Framework detection from dependencies

Parses manifest files to detect frameworks and libraries.

**npm frameworks** (from `package.json` dependencies, devDependencies, peerDependencies):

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

**Python frameworks** (from `pyproject.toml` PEP 621 dependencies, optional-dependencies, dependency-groups, or `requirements.txt`):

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

### 4. IaC type detection

Checks for Infrastructure as Code markers:

| Marker | IaC Type | Notes |
|---|---|---|
| `Dockerfile` | docker | -- |
| `docker-compose.yml` / `.yaml` | docker | -- |
| `cdk.json` | cdk | -- |
| `template.yaml` / `.yml` | cloudformation | Only if file contains `AWSTemplateFormatVersion` |
| `Chart.yaml` / `.yml` | helm | -- |
| `*.tf` files | terraform | Also detected from `.tf` extension in phase 2 |
| YAML with `apiVersion` + `kind` | kubernetes | Samples up to 20 YAML files |

### 5. Source directory discovery

Probes well-known directory names and infers the primary language of each by sampling up to 50 files:

| Directory candidates |
|---|
| `src`, `lib`, `app`, `frontend/src`, `backend/src`, `packages`, `cmd`, `internal`, `pkg` |

Each discovered directory is mapped to its dominant language (e.g., `{"src": "python", "frontend/src": "typescript"}`).

---

## ProjectProfile output

The detection result is a `ProjectProfile` Pydantic model:

```json
{
  "languages": ["python", "typescript"],
  "frameworks": ["fastapi", "pydantic", "pytest", "react"],
  "iac_types": ["docker", "kubernetes"],
  "manifest_files": ["pyproject.toml", "package.json"],
  "src_dirs": {
    "src": "python",
    "frontend/src": "typescript"
  }
}
```

This profile is used by `select_scanners()` in the scanner catalog to determine which of the 19 scanners to run.

---

## Running detection

```bash
# Print JSON profile to stdout
codeprobe detect .

# Generate .codeprobe.toml from detected profile
codeprobe init .
```

Source: `src/codeprobe/detect.py`
