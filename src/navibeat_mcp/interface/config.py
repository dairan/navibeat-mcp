"""Reads local configuration from environment variables."""

from __future__ import annotations

from collections.abc import Mapping

from navibeat_mcp.domain.errors import InvalidConfigError
from navibeat_mcp.domain.models import (
    DEFAULT_SHORTCUT_NAME,
    DEFAULT_TIMEOUT_SECONDS,
    BridgeSettings,
)

ENV_SHORTCUT_NAME = "NAVIBEAT_SHORTCUT_NAME"
ENV_TIMEOUT_SECONDS = "NAVIBEAT_TIMEOUT_SECONDS"


def load_settings(env: Mapping[str, str]) -> BridgeSettings:
    """Build validated settings from ``env``; raises InvalidConfigError."""
    name = env.get(ENV_SHORTCUT_NAME, DEFAULT_SHORTCUT_NAME)
    raw_timeout = env.get(ENV_TIMEOUT_SECONDS)
    timeout = DEFAULT_TIMEOUT_SECONDS
    if raw_timeout is not None:
        try:
            timeout = float(raw_timeout)
        except ValueError:
            raise InvalidConfigError(f"{ENV_TIMEOUT_SECONDS} must be a number.") from None
    return BridgeSettings(shortcut_name=name, timeout_seconds=timeout)
