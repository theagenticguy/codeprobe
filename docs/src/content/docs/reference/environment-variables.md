---
title: Environment Variables
description: Every CODEPROBE_ environment variable with defaults and behavior.
sidebar:
  order: 3
---

All codeprobe configuration uses the `CODEPROBE_` prefix. Values load from the shell, inline invocation, or a `.env` file in the working directory.

---

## Variables

| Variable | Type | Default | Description |
|---|---|---|---|
| `CODEPROBE_APP_NAME` | string | `codeprobe` | Logging identifier |
| `CODEPROBE_DEBUG` | bool | `false` | Enable debug output and diagnostics |
| `CODEPROBE_LOG_LEVEL` | string | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `CODEPROBE_OUTPUT_FORMAT` | string | `rich` | `rich`, `json`, or `plain` |

---

## Setting values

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

### `.env` file

Create `.env` in the working directory:

```
CODEPROBE_APP_NAME=codeprobe
CODEPROBE_DEBUG=false
CODEPROBE_LOG_LEVEL=INFO
CODEPROBE_OUTPUT_FORMAT=rich
```

pydantic-settings reads `.env` automatically. Values in the shell environment take precedence over `.env`.

---

## CLI flag equivalents

| Env variable | CLI flag | Precedence |
|---|---|---|
| `CODEPROBE_DEBUG` | `--debug` | CLI wins |
| `CODEPROBE_OUTPUT_FORMAT` | `--output-format` | CLI wins |

---

## Implementation

Settings are implemented with `pydantic-settings`. The `Settings` class is a singleton accessed via `get_settings()`, cached with `@lru_cache`. Tests can force a reload via `get_settings.cache_clear()`.

Source: `src/codeprobe/config.py`.
