"""Immutable domain models. No I/O lives here."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from navibeat_mcp.domain.errors import InvalidConfigError

DEFAULT_SHORTCUT_NAME = "NaviBeat Bridge"
DEFAULT_TIMEOUT_SECONDS = 10.0
MIN_TIMEOUT_SECONDS = 1.0
MAX_TIMEOUT_SECONDS = 30.0

# Letters and digits first (so it can never look like a CLI flag), then a short
# run of letters, digits, space, underscore, dot or dash. No control characters
# and no path separators can match.
SHORTCUT_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}")


class BackendKind(StrEnum):
    """How navibeat-mcp talks to NaviBeat."""

    AX = "ax"
    SHORTCUTS = "shortcuts"
    HYBRID = "hybrid"
    AUTO = "auto"  # choose at startup: hybrid when the shortcut is installed, else ax


class NaviBeatAction(StrEnum):
    """Closed allowlist of actions a backend may support.

    No backend supports all of them: each declares its own ``capabilities``.
    """

    GET_CURRENT_TRACK = "get_current_track"
    PLAY_PAUSE = "play_pause"
    PAUSE = "pause"
    RESUME = "resume"
    NEXT = "next"
    PREVIOUS = "previous"
    FAVORITE = "favorite"
    TOGGLE_FAVORITE = "toggle_favorite"
    SHUFFLE_LIBRARY = "shuffle_library"
    PLAY_FAVORITES = "play_favorites"
    PLAY_NEXT_TRACK = "play_next_track"
    AUTOMIX_ON = "automix_on"
    AUTOMIX_OFF = "automix_off"
    TOGGLE_AUTOMIX = "toggle_automix"
    OFFLINE_ON = "offline_on"
    OFFLINE_OFF = "offline_off"
    STOP = "stop"
    VOLUME_UP = "volume_up"
    VOLUME_DOWN = "volume_down"
    SEEK_FORWARD_10S = "seek_forward_10s"
    SEEK_BACKWARD_10S = "seek_backward_10s"
    TOGGLE_SHUFFLE = "toggle_shuffle"
    TOGGLE_REPEAT = "toggle_repeat"


@dataclass(frozen=True, slots=True)
class BridgeSettings:
    """Validated local configuration."""

    shortcut_name: str = DEFAULT_SHORTCUT_NAME
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        if SHORTCUT_NAME_PATTERN.fullmatch(self.shortcut_name) is None:
            raise InvalidConfigError(
                "NAVIBEAT_SHORTCUT_NAME must start with a letter or digit, be at most 64 "
                "characters, and use only letters, digits, spaces, '_', '.' or '-'."
            )
        if not MIN_TIMEOUT_SECONDS <= self.timeout_seconds <= MAX_TIMEOUT_SECONDS:
            raise InvalidConfigError(
                f"NAVIBEAT_TIMEOUT_SECONDS must be between {MIN_TIMEOUT_SECONDS:g} "
                f"and {MAX_TIMEOUT_SECONDS:g}."
            )


@dataclass(frozen=True, slots=True)
class TrackInfo:
    """The track NaviBeat is currently playing."""

    title: str
    artist: str
    album: str | None = None
    audio_format: str | None = None
    automix_source: str | None = None
    backend: BackendKind | None = None


@dataclass(frozen=True, slots=True)
class ActionResult:
    """Outcome of a command action."""

    action: NaviBeatAction
    ok: bool = True


@dataclass(frozen=True, slots=True)
class DoctorCheck:
    """One line of the diagnostic report."""

    name: str
    ok: bool
    detail: str


@dataclass(frozen=True, slots=True)
class DoctorReport:
    """Result of the setup diagnostic."""

    checks: tuple[DoctorCheck, ...]

    @property
    def ok(self) -> bool:
        return all(check.ok for check in self.checks)
