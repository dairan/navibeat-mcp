"""Reads local configuration from environment variables."""

from __future__ import annotations

from collections.abc import Mapping

from navibeat_mcp.domain.errors import InvalidConfigError
from navibeat_mcp.domain.models import (
    DEFAULT_SHORTCUT_NAME,
    DEFAULT_TIMEOUT_SECONDS,
    BackendKind,
    BridgeSettings,
)

ENV_SHORTCUT_NAME = "NAVIBEAT_SHORTCUT_NAME"
ENV_TIMEOUT_SECONDS = "NAVIBEAT_TIMEOUT_SECONDS"
ENV_BACKEND = "NAVIBEAT_BACKEND"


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


def load_backend_kind(env: Mapping[str, str]) -> BackendKind:
    """Which backend to use: ``ax`` (default) or ``shortcuts``; raises InvalidConfigError."""
    raw = env.get(ENV_BACKEND, BackendKind.AX.value).strip().lower()
    try:
        return BackendKind(raw)
    except ValueError:
        allowed = ", ".join(kind.value for kind in BackendKind)
        raise InvalidConfigError(f"{ENV_BACKEND} must be one of: {allowed}.") from None
