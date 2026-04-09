---
title: Configuration
description: Configure codeprobe with .codeprobe.toml and environment variables.
sidebar:
  order: 3
---

codeprobe works with zero configuration out of the box. For more control, use a `.codeprobe.toml` file and environment variables.

---

## .codeprobe.toml

The project config file lives at the repository root. Generate one automatically with:

```bash
codeprobe init .
```

### Full format

```toml
# codeprobe project configuration

[project]
languages = ["python", "typescript"]
frameworks = ["fastapi", "pytest", "react"]
iac_types = ["docker", "terraform"]

[scanners]
# Lock to specific scanners (overrides auto-detection):
# explicit = ["ruff", "ty", "semgrep", "bandit"]

# Disable specific scanners from auto-detection:
# disabled = ["vulture", "radon"]

# Add scanners beyond what auto-detection selects:
# extra = ["checkov", "trivy"]

[src_dirs]
src = "src"       # python
frontend_src = "frontend/src"  # typescript
```

### Scanner selection logic

1. If `scanners.explicit` is set, only those scanners run (overrides everything else).
2. Otherwise, codeprobe auto-detects scanners based on the project profile:
   - Cross-language scanners (semgrep, betterleaks, osv, gitnexus) always match.
   - Language-specific scanners match if the project contains that language.
   - IaC scanners match if the project contains matching IaC types.
3. Scanners in `scanners.disabled` are removed from the selection.
4. Scanners in `scanners.extra` are added on top of the auto-detected set.

---

## Environment variables

All environment variables use the `CODEPROBE_` prefix. Settings can also be loaded from a `.env` file in the current directory.

| Variable | Default | Description |
|---|---|---|
| `CODEPROBE_APP_NAME` | `codeprobe` | Application name used for identification and logging |
| `CODEPROBE_DEBUG` | `false` | Enable debug mode for verbose output and additional diagnostics |
| `CODEPROBE_LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `CODEPROBE_OUTPUT_FORMAT` | `rich` | Output format for CLI responses (`rich`, `json`, `plain`) |

### Examples

```bash
# Enable debug output
CODEPROBE_DEBUG=true codeprobe scan .

# Use JSON output format
CODEPROBE_OUTPUT_FORMAT=json codeprobe scan .

# Set via .env file
echo "CODEPROBE_DEBUG=true" >> .env
echo "CODEPROBE_LOG_LEVEL=DEBUG" >> .env
```

---

## Auto-detection behavior

When no `.codeprobe.toml` exists, or when the `[project]` section is absent, codeprobe auto-detects the project profile by:

1. **File extension scanning** -- Walks the repository (skipping `.git`, `node_modules`, `__pycache__`, `.venv`, `dist`, `build`) and maps extensions to languages (`.py` -> python, `.ts`/`.tsx` -> typescript, `.go` -> go, `.rs` -> rust, `.java` -> java, `.rb` -> ruby, `.tf` -> terraform).

2. **Manifest parsing** -- Checks for manifest files at the repo root: `pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`, `pom.xml`, `build.gradle`, `build.gradle.kts`, `Gemfile`, `requirements.txt`, `setup.cfg`, `setup.py`.

3. **Framework detection** -- Parses dependencies from `package.json` (react, next, vue, angular, express, fastify, playwright, cypress, vitest) and `pyproject.toml` / `requirements.txt` (fastapi, django, flask, pytest, strands, boto3, sqlalchemy, pydantic, langchain).

4. **IaC markers** -- Checks for `Dockerfile`, `docker-compose.yml`, `cdk.json`, `template.yaml` (with `AWSTemplateFormatVersion` check), `Chart.yaml`, `.tf` files, and Kubernetes manifests (YAML files with `apiVersion` and `kind`).

5. **Source directory discovery** -- Probes well-known directories (`src`, `lib`, `app`, `frontend/src`, `backend/src`, `packages`, `cmd`, `internal`, `pkg`) and infers the primary language of each from file extension sampling.

---

## Output directory

All codeprobe artifacts are written to `.codeprobe/` inside the repository root:

| File | Command | Description |
|---|---|---|
| `.codeprobe/scan.sarif` | `scan` | Merged SARIF v2.1.0 report from all scanners |
| `.codeprobe/heuristic_summary.json` | `index` | Compact metrics from deterministic indexing |
| `.codeprobe.toml` | `init` | Project configuration (at repo root, not inside `.codeprobe/`) |
