---
name: configure
description: "Configure codeprobe for a repository. Auto-detects project type and generates .codeprobe.toml. Use when user says 'configure codeprobe', 'set up scanning', 'initialize codeprobe', 'what scanners should I use', 'set up static analysis', or 'configure linting'."
---

Configure codeprobe for the current repository.

## Steps

1. Run `uv run codeprobe detect .` to identify languages, frameworks, and IaC types
2. Load the configure skill for recommendations and config generation
3. Run `uv run codeprobe check` to verify tool availability
4. Generate `.codeprobe.toml` and recommend tooling configuration
