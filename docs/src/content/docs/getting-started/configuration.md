---
title: Configuration
description: .codeprobe.toml schema, environment variables, and mise.toml integration.
sidebar:
  order: 3
---

codeprobe runs with zero configuration. Override via `.codeprobe.toml`, environment variables, or `mise.toml` tasks.

---

## `.codeprobe.toml`

Lives at the repo root. Generate one with `codeprobe init .`.

```toml
[project]
languages = ["python", "typescript"]
frameworks = ["fastapi", "pytest", "react"]
iac_types = ["docker", "terraform"]
contracts = ["openapi"]

[scanners]
# Lock to specific scanners (overrides auto-detection):
# explicit = ["ruff", "ty", "semgrep", "bandit"]

# Disable specific scanners from auto-detection:
# disabled = ["vulture", "radon"]

# Add scanners beyond the auto-detected set:
# extra = ["checkov", "trivy"]

[src_dirs]
src = "src"                    # python
frontend_src = "frontend/src"  # typescript
```

### Selection logic

The `select_scanners()` function in `src/codeprobe/scanners/catalog.py` resolves the final list:

1. If `scanners.explicit` is set, only those scanners run. Validates every name against the catalog.
2. Otherwise, catalog entries match the profile:
   - Contract-specific scanners (`openapi`) match only when `profile.contracts` overlaps their declared contracts.
   - Cross-language scanners (empty `languages`) always match — e.g., `semgrep`, `betterleaks`, `osv`, `grype`, `gitnexus`, `clamav`.
   - Language-specific scanners match on language overlap.
   - IaC-specific scanners match on IaC-type overlap.
3. `scanners.disabled` are subtracted.
4. `scanners.extra` are added on top.

---

## Environment variables

All env vars use the `CODEPROBE_` prefix. Values can come from the shell, inline invocation, or a `.env` file in the working directory.

| Variable | Type | Default | Description |
|---|---|---|---|
| `CODEPROBE_APP_NAME` | string | `codeprobe` | Logging identifier |
| `CODEPROBE_DEBUG` | bool | `false` | Enable debug output |
| `CODEPROBE_LOG_LEVEL` | string | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `CODEPROBE_OUTPUT_FORMAT` | string | `rich` | `rich`, `json`, or `plain` |

```bash
CODEPROBE_DEBUG=true codeprobe scan .
echo "CODEPROBE_LOG_LEVEL=DEBUG" >> .env
```

Full schema: [environment variables](/codeprobe/reference/environment-variables/).

---

## `mise.toml` integration

The bootstrap pipeline works with `mise` for tool versions. Pin node, python, and the scanner tools:

```toml
[tools]
python = "3.13"
node = "22"
uv = "latest"
gh = "latest"
grype = "latest"
trivy = "latest"
semgrep = "latest"
osv-scanner = "latest"
syft = "latest"
"npm:gitnexus" = "1.6.2"
"npm:@stoplight/spectral-cli" = "6.15.0"
"aqua:betterleaks/betterleaks" = "latest"

[env]
_.python.venv = { path = ".venv", create = true }

[tasks.scan]
description = "Run all static analysis scanners"
run = "uv run codeprobe scan ."

[tasks."scan:sarif"]
run = "uv run codeprobe scan . --format sarif --output .codeprobe/scan.sarif"

[tasks."scan:quick"]
run = "uv run codeprobe scan . --scanners ruff --scanners ty --scanners betterleaks"

[tasks.check]
description = "Default gate — lint, format, typecheck, test, plugin + bootstrap checks"
depends = ["lint", "format:check", "typecheck", "test", "plugin:check", "plugin:version-check", "bootstrap:verify"]
```

`mise run check` is the default local gate. It runs lint / format / typecheck / test plus three plugin-integrity checks:

- `plugin:check` — `.claude/plugins/codeprobe` must be a symlink to the bundled template.
- `plugin:version-check` — asserts `plugin.json` and `marketplace.json` agree on the plugin version.
- `bootstrap:verify` — diffs the installed plugin against the template byte-for-byte.

---

## Output directory

Everything codeprobe writes lands in `.codeprobe/` at the repo root:

| Path | Writer | Description |
|---|---|---|
| `.codeprobe/scan.sarif` | `scan` | Merged SARIF v2.1.0 with codeprobe `properties` bag |
| `.codeprobe/heuristic_summary.json` | `index` | Compact volume / health / git / graph / temporal rollup |
| `.codeprobe/git_temporal.json` | `index` | 12 deterministic temporal signals per file |
| `.codeprobe/git_hotspots.json` | `index` | Top-30 churn files |
| `.codeprobe/git_cochanges.json` | `index` | Co-change map for top hotspots |
| `.codeprobe/CONTEXT.orientation.md` | `index` | Repomix orientation |
| `.codeprobe/CONTEXT.signatures.md` | `index` | Repomix compressed signatures |
| `.codeprobe/files.all.txt` | `index` | Full file manifest |
| `.codeprobe/history/risk_*.json` | `verdict` | Point-in-time risk snapshots for trend analysis |
| `.codeprobe.toml` | `init` | Project configuration (at the repo root, not inside `.codeprobe/`) |

---

## Next

- [CLI reference](/codeprobe/user-guide/cli-reference/)
- [Scanner catalog](/codeprobe/user-guide/scanners/)
- [Project detection](/codeprobe/reference/project-detection/)
