# syntax=docker/dockerfile:1
#
# GitNexus CLI sidecar image
# --------------------------
# The published image `ghcr.io/abhigyanpatwari/gitnexus:latest` is a
# web-UI server — it does NOT expose the `gitnexus` CLI.  This image wraps
# the npm package so that CI jobs, Claude Code hooks, and local developers
# can all run the CLI reproducibly without installing Node/npm directly.
#
# Build locally:
#   docker build -t gitnexus-sidecar:1.6.2 \
#     -f gitnexus-sidecar.Dockerfile .
#
# Usage (default entrypoint runs `gitnexus analyze`):
#   docker run --rm -v "$PWD:/workspace" -w /workspace \
#     gitnexus-sidecar:1.6.2
#
# Usage (MCP stdio server):
#   docker run --rm -i -v "$PWD:/workspace" -w /workspace \
#     gitnexus-sidecar:1.6.2 mcp
#
# Usage (HTTP server):
#   docker run --rm -p 4747:4747 -v "$PWD:/workspace" -w /workspace \
#     gitnexus-sidecar:1.6.2 serve
#
# Version is pinned to keep reindex output byte-reproducible across hosts.
FROM node:22-alpine

# GitNexus depends on `tree-sitter`, which compiles a native addon via
# node-gyp. node-gyp requires Python, make, and a C/C++ toolchain. We
# install them as a virtual build-deps package so we can drop them in the
# same layer once the install finishes — keeps the final image lean.
RUN apk add --no-cache --virtual .build-deps python3 make g++ \
 && npm install --global --no-audit --no-fund gitnexus@1.6.2 \
 && apk del .build-deps \
 && rm -rf /root/.npm /tmp/*

WORKDIR /workspace

ENTRYPOINT ["gitnexus"]
CMD ["analyze"]
