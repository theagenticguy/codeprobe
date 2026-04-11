---
name: bootstrap
description: Set up the complete codeprobe developer experience for a repository
allowed-tools: Bash, Read, Write, Glob, Grep
---

Bootstrap a repository with the full codeprobe developer experience.

Run the bootstrap command to set up everything:

```bash
uv run codeprobe bootstrap $ARGUMENTS
```

If no arguments are provided, bootstrap the current directory:

```bash
uv run codeprobe bootstrap .
```

After bootstrapping completes, verify the setup by checking the generated files
and running a quick scan to confirm everything works.
