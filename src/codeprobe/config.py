"""Configuration module using pydantic-settings.

This module provides application configuration management through environment
variables using pydantic-settings. Settings are loaded from environment variables
with the CODEPROBE_ prefix and optionally from a .env file.

Example:
    >>> from codeprobe.config import get_settings
    >>> settings = get_settings()
    >>> print(settings.app_name)
    'codeprobe'

Environment Variables:
    CODEPROBE_APP_NAME: Application name (default: "codeprobe")
    CODEPROBE_DEBUG: Enable debug mode (default: False)
    CODEPROBE_LOG_LEVEL: Logging level (default: "INFO")
    CODEPROBE_OUTPUT_FORMAT: Output format - "rich", "json", or "plain" (default: "rich")
"""

from __future__ import annotations

import functools
import tomllib
from pathlib import Path  # noqa: TC003 -- used at runtime in load_project_config
from typing import Any, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_OUTPUT_DIR = ".codeprobe"
"""Default output directory name for analysis artifacts."""


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Settings are loaded from environment variables prefixed with CODEPROBE_
    and optionally from a .env file in the current working directory.

    Attributes:
        app_name: The application name used for identification and logging.
        debug: Enable debug mode for verbose output and additional diagnostics.
        log_level: Logging level for the application logger.
        output_format: Output format for CLI responses.
    """

    model_config = SettingsConfigDict(
        env_prefix="CODEPROBE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(
        default="codeprobe",
        description="Application name used for identification and logging",
    )
    debug: bool = Field(
        default=False,
        description="Enable debug mode for verbose output and additional diagnostics",
    )
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )
    output_format: Literal["rich", "json", "plain"] = Field(
        default="rich",
        description="Output format for CLI responses",
    )


def load_project_config(repo_path: Path) -> dict[str, Any]:
    """Load ``.codeprobe.toml`` project config from the repo root.

    Returns the parsed TOML as a dict, or an empty dict if the file
    does not exist or cannot be parsed.

    Args:
        repo_path: Path to the repository root.

    Returns:
        Parsed config dict (may be empty).
    """
    config_path = repo_path / ".codeprobe.toml"
    if not config_path.exists():
        return {}
    try:
        return tomllib.loads(config_path.read_text())
    except (ValueError, OSError):
        return {}


@functools.lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get application settings instance (cached singleton).

    Returns the same Settings instance on subsequent calls. Settings are
    loaded from environment variables and the optional .env file on first call.

    Call ``get_settings.cache_clear()`` if you need to reload from environment
    (e.g., in tests).

    Returns:
        Settings instance loaded from environment.

    Example:
        >>> settings = get_settings()
        >>> settings.debug
        False
        >>> settings.log_level
        'INFO'
    """
    return Settings()
