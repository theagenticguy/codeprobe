---
title: Environment Variables
description: All CODEPROBE_ environment variables with defaults and descriptions.
sidebar:
  order: 2
---

All codeprobe configuration is driven by environment variables with the `CODEPROBE_` prefix. Variables can also be set via a `.env` file in the current working directory.

---

## Variables

| Variable | Type | Default | Description |
|---|---|---|---|
| `CODEPROBE_APP_NAME` | `string` | `codeprobe` | Application name used for identification and logging |
| `CODEPROBE_DEBUG` | `bool` | `false` | Enable debug mode for verbose output and additional diagnostics |
| `CODEPROBE_LOG_LEVEL` | `string` | `INFO` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `CODEPROBE_OUTPUT_FORMAT` | `string` | `rich` | Output format for CLI responses: `rich`, `json`, `plain` |

---

## Setting variables

### Shell export

```bash
export CODEPROBE_DEBUG=true
export CODEPROBE_LOG_LEVEL=DEBUG
codeprobe scan .
```

### Inline

```bash
CODEPROBE_DEBUG=true codeprobe scan .
```

### .env file

Create a `.env` file in the current directory:

```
CODEPROBE_APP_NAME=codeprobe
CODEPROBE_DEBUG=false
CODEPROBE_LOG_LEVEL=INFO
CODEPROBE_OUTPUT_FORMAT=rich
```

The `.env` file is read automatically by pydantic-settings. Values in the environment take precedence over `.env` values.

---

## CLI flag equivalents

Some environment variables can also be set via CLI flags:

| Env Variable | CLI Flag | Notes |
|---|---|---|
| `CODEPROBE_DEBUG` | `--debug` | CLI flag overrides env var |
| `CODEPROBE_OUTPUT_FORMAT` | `--output-format` | CLI flag overrides env var |

---

## Settings implementation

Settings are implemented using `pydantic-settings` with the `CODEPROBE_` prefix. The `Settings` class is a singleton accessed via `get_settings()`, cached with `@lru_cache`. Call `get_settings.cache_clear()` to force reload (e.g., in tests).

Source: `src/codeprobe/config.py`
