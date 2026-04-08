# Installation

## Prerequisites

### Python Environment

- **Python 3.13+** (required)
- **uv** (Astral's fast package manager)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### AWS Configuration

Requires AWS credentials configured for Amazon Bedrock access:

```bash
aws configure
# or set environment variables
export AWS_PROFILE=your-profile
export AWS_REGION=us-east-1
```

Default model: `global.anthropic.claude-opus-4-6-v1` (configurable via `CODEPROBE_MODEL_ID`)

### External CLI Tools

| Tool | Installation | Purpose |
|------|--------------|---------|
| **ripgrep** | `cargo install ripgrep` | File search and manifest creation |
| **gitnexus** | `npm install -g gitnexus` | Structural code intelligence (Tree-sitter parsing, clustering, execution flows) |
| **repomix** | `npm install -g repomix` | Code bundling with Tree-sitter compression |
| **npx** | Included with Node.js | Required for context7 library docs and knip dead code detection |

Optional static analysis tools (enrich indexer output):

| Tool | Installation | Purpose |
|------|--------------|---------|
| **semgrep** | `pip install semgrep` or `brew install semgrep` | Security findings and OWASP scanning |
| **ty** | `uv tool install ty` | Python type checker |
| **ruff** | `uv tool install ruff` | Python linter |
| **radon** | `pip install radon` | Cyclomatic complexity analysis |
| **vulture** | `pip install vulture` | Python dead code detection |

---

## Install

=== "uv tool (recommended)"

    ```bash
    uv tool install codeprobe
    ```

    This installs the CLI globally and makes the `codeprobe` command available.

=== "Development setup"

    ```bash
    git clone https://github.com/theagenticguy/codeprobe.git
    cd codeprobe
    uv sync --all-groups
    uv run codeprobe
    ```

    This installs all dependency groups including dev tools (ruff, pytest, commitizen) and security tools (bandit, semgrep).

## Verify Installation

```bash
# Check version
codeprobe --version

# Verify external tool dependencies
codeprobe check

# Show help
codeprobe --help
```

The `check` command verifies that core tools (ripgrep, gitnexus, repomix, npx), static analysis tools (semgrep, ruff, ty, radon, vulture, pipdeptree), security scanners (betterleaks, bandit, osv-scanner), and AWS credentials are available. See [Check Command](check-command.md) for details.
