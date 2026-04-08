"""Exception hierarchy for codeprobe."""


class CodeprobeError(Exception):
    """Base exception for all codeprobe errors."""


class SubprocessError(CodeprobeError):
    """Subprocess execution failed."""

    def __init__(self, cmd: str, exit_code: int, stderr: str):
        """Initialize SubprocessError with command details."""
        self.cmd = cmd
        self.exit_code = exit_code
        self.stderr = stderr
        super().__init__(f"Command failed (exit code {exit_code}): {cmd}")


class JSONParseError(CodeprobeError):
    """Failed to parse JSON output."""


class ValidationError(CodeprobeError):
    """Input validation failed."""


class ToolExecutionError(CodeprobeError):
    """Tool execution failed."""
