"""Domain error hierarchy.

Every error carries a message that is safe to show to an LLM or a human:
actionable, and free of tracebacks or absolute user paths.
"""

from __future__ import annotations

import re

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]+")
_ABSOLUTE_PATH = re.compile(r"(?<![\w:/])/(?:[\w.@~+-]+/)*[\w.@~+-]+")
_MAX_REASON_LENGTH = 200


def sanitize_reason(text: str) -> str:
    """Make free text from outside the process safe to relay to an LLM.

    Control characters become spaces, absolute paths are redacted, and the
    result is truncated.
    """
    cleaned = _CONTROL_CHARS.sub(" ", text).strip()
    cleaned = _ABSOLUTE_PATH.sub("<path>", cleaned)
    if len(cleaned) > _MAX_REASON_LENGTH:
        cleaned = cleaned[: _MAX_REASON_LENGTH - 3] + "..."
    return cleaned


class DomainError(Exception):
    """Base class for all errors the application layer may raise."""


class UnsupportedOSError(DomainError):
    """The host is not macOS, so Apple Shortcuts is unavailable."""

    def __init__(self) -> None:
        super().__init__(
            "navibeat-mcp only works on macOS because it relies on the Shortcuts app. "
            "Run navibeat-mcp doctor for details."
        )


class ShortcutNotFoundError(DomainError):
    """The configured bridge shortcut is not installed."""

    def __init__(self, shortcut_name: str) -> None:
        super().__init__(
            f"Shortcut '{shortcut_name}' not found. Run navibeat-mcp doctor for setup instructions."
        )
        self.shortcut_name = shortcut_name


class BridgeTimeoutError(DomainError):
    """The bridge shortcut did not answer in time."""

    def __init__(self, shortcut_name: str, timeout_seconds: float) -> None:
        super().__init__(
            f"Shortcut '{shortcut_name}' did not finish within {timeout_seconds:g}s. "
            "Make sure NaviBeat is installed and not waiting on a dialog."
        )


class BridgeProtocolError(DomainError):
    """The bridge answered, but not according to the documented protocol."""

    def __init__(self, detail: str) -> None:
        super().__init__(
            f"The NaviBeat Bridge shortcut returned an unexpected response: {detail}. "
            "Check it against docs/SHORTCUT_SPEC.md or run navibeat-mcp doctor."
        )


class BridgeActionError(DomainError):
    """The bridge understood the request and reported that it failed."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"NaviBeat could not complete the action: {sanitize_reason(reason)}")


class InvalidConfigError(DomainError):
    """A local configuration value is invalid."""


class UnknownActionError(DomainError):
    """The requested action is not part of the closed allowlist."""

    def __init__(self) -> None:
        super().__init__("That action is not supported.")
