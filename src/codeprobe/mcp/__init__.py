"""MCP server + multi-repo registry for codeprobe."""

from .registry import Registry, RepoEntry
from .server import mcp

__all__ = ["RepoEntry", "Registry", "mcp"]
