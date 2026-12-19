"""Use cases. Depends only on domain and ports."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from navibeat_mcp.domain.errors import UnknownActionError, UnsupportedActionError
from navibeat_mcp.domain.models import (
    ActionResult,
    BackendKind,
    DoctorReport,
    NaviBeatAction,
    TrackInfo,
)
from navibeat_mcp.domain.text import clean_untrusted_text
from navibeat_mcp.ports.backend import NaviBeatBackend

AutomixMode = Literal["on", "off", "toggle"]

_AUTOMIX_ACTIONS: Mapping[str, NaviBeatAction] = {
    "on": NaviBeatAction.AUTOMIX_ON,
    "off": NaviBeatAction.AUTOMIX_OFF,
    "toggle": NaviBeatAction.TOGGLE_AUTOMIX,
}


def _clean_optional(text: str | None) -> str | None:
    return (clean_untrusted_text(text) or None) if text is not None else None


class NaviBeatService:
    """Validates requests against the backend's capabilities and cleans its answers."""

    def __init__(self, backend: NaviBeatBackend) -> None:
        self._backend = backend

    @property
    def backend_name(self) -> BackendKind:
        return self._backend.name

    @property
    def capabilities(self) -> frozenset[NaviBeatAction]:
        return self._backend.capabilities

    def get_current_track(self) -> TrackInfo:
        """Read the track; every text field is untrusted input and is sanitized here."""
        raw = self._backend.get_current_track()
        return TrackInfo(
            title=clean_untrusted_text(raw.title) or "(untitled)",
            artist=clean_untrusted_text(raw.artist),
            album=_clean_optional(raw.album),
            audio_format=_clean_optional(raw.audio_format),
            automix_source=_clean_optional(raw.automix_source),
            backend=raw.backend,
        )

    def execute(self, action: NaviBeatAction | str) -> ActionResult:
        """Run a command action the active backend supports."""
        try:
            parsed = NaviBeatAction(action)
        except ValueError:
            raise UnknownActionError from None
        if parsed is NaviBeatAction.GET_CURRENT_TRACK:
            raise UnknownActionError
        if parsed not in self._backend.capabilities:
            raise UnsupportedActionError(parsed.value, self._backend.name.value)
        self._backend.execute_action(parsed)
        return ActionResult(action=parsed)

    def set_automix(self, mode: AutomixMode) -> ActionResult:
        action = _AUTOMIX_ACTIONS.get(mode)
        if action is None:
            raise UnknownActionError
        return self.execute(action)

    def set_offline_mode(self, *, enabled: bool) -> ActionResult:
        return self.execute(NaviBeatAction.OFFLINE_ON if enabled else NaviBeatAction.OFFLINE_OFF)

    def doctor(self) -> DoctorReport:
        return DoctorReport(self._backend.health_checks())


__all__ = ["AutomixMode", "NaviBeatService"]
