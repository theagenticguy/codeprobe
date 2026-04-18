#!/usr/bin/env bash
# PostToolUse hook: reindex GitNexus after a successful `git commit` or
# `git merge` Bash tool call. Non-blocking — kicks off `gitnexus analyze`
# in the background via nohup so the tool response is not delayed.
#
# Hook receives JSON on stdin of the form:
#   { "tool_name": "Bash",
#     "tool_input": { "command": "..." },
#     "tool_response": { ... } }
#
# Silent on stdout in the no-op paths. Emits a single JSON line with a
# systemMessage only when a reindex is actually launched.
set -euo pipefail

# jq required to parse stdin; if unavailable, exit silently (hook is best-effort).
if ! command -v jq >/dev/null 2>&1; then
  exit 0
fi

payload=$(cat)
tool=$(printf '%s' "$payload" | jq -r '.tool_name // ""')
cmd=$(printf '%s' "$payload" | jq -r '.tool_input.command // ""')

# Only care about Bash invocations.
if [ "$tool" != "Bash" ]; then
  exit 0
fi

# Only fire on git commit / git merge — match both plain and `cd ... && git ...` forms.
if ! printf '%s' "$cmd" | grep -qE '^(cd [^;]+ && )?git (commit|merge)\b'; then
  exit 0
fi

# Only if the repo is already indexed — otherwise bootstrap will cover it.
if [ ! -d ".gitnexus" ]; then
  exit 0
fi

# npx is required for the fallback path. If Node.js isn't installed, skip.
if ! command -v npx >/dev/null 2>&1; then
  exit 0
fi

LOG_DIR=".codeprobe/logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/gitnexus-reindex-$(date +%s).log"

# Preserve embeddings if the prior index had them — `gitnexus analyze`
# deletes existing embeddings unless --embeddings is passed.
ARGS="analyze --skip-agents-md"
if [ -f ".gitnexus/meta.json" ] && \
   jq -e '.stats.embeddings > 0' .gitnexus/meta.json >/dev/null 2>&1; then
  ARGS="$ARGS --embeddings"
fi

# shellcheck disable=SC2086  # ARGS is a deliberately word-split command tail
nohup npx gitnexus $ARGS > "$LOG_FILE" 2>&1 &
disown || true

jq -n --arg log "$LOG_FILE" '{
  continue: true,
  systemMessage: ("GitNexus reindex started in background (log: " + $log + ")")
}'
