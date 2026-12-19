"""Use cases. Depends only on domain and ports."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from typing import Any, Literal

from navibeat_mcp.domain.errors import (
    BridgeActionError,
    BridgeProtocolError,
    UnknownActionError,
)
from navibeat_mcp.domain.models import (
    ActionResult,
    BridgeSettings,
    DoctorCheck,
    DoctorReport,
    NaviBeatAction,
    TrackInfo,
)
from navibeat_mcp.domain.text import clean_untrusted_text
from navibeat_mcp.ports.runner import ShortcutRunner

logger = logging.getLogger(__name__)

AutomixMode = Literal["on", "off", "toggle"]

_AUTOMIX_ACTIONS: Mapping[str, NaviBeatAction] = {
    "on": NaviBeatAction.AUTOMIX_ON,
    "off": NaviBeatAction.AUTOMIX_OFF,
    "toggle": NaviBeatAction.TOGGLE_AUTOMIX,
}


class NaviBeatService:
    """Validates requests, talks to the bridge and interprets its answers."""

    def __init__(self, runner: ShortcutRunner, settings: BridgeSettings) -> None:
        self._runner = runner
        self._settings = settings

    def get_current_track(self) -> TrackInfo:
        data = self._call(NaviBeatAction.GET_CURRENT_TRACK)
        title = data.get("title")
        artist = data.get("artist", "")
        album = data.get("album")
        if not isinstance(title, str) or not title:
            raise BridgeProtocolError("missing 'title' in the track response")
        if not isinstance(artist, str):
            raise BridgeProtocolError("'artist' must be a string")
        clean_album = clean_untrusted_text(album) if isinstance(album, str) else ""
        return TrackInfo(
            title=clean_untrusted_text(title) or "(untitled)",
            artist=clean_untrusted_text(artist),
            album=clean_album or None,
        )

    def execute(self, action: NaviBeatAction | str) -> ActionResult:
        """Run a command action from the closed allowlist."""
        try:
            parsed = NaviBeatAction(action)
        except ValueError:
            raise UnknownActionError from None
        if parsed is NaviBeatAction.GET_CURRENT_TRACK:
            raise UnknownActionError
        self._call(parsed)
        return ActionResult(action=parsed)

    def set_automix(self, mode: AutomixMode) -> ActionResult:
        action = _AUTOMIX_ACTIONS.get(mode)
        if action is None:
            raise UnknownActionError
        return self.execute(action)

    def set_offline_mode(self, *, enabled: bool) -> ActionResult:
        return self.execute(NaviBeatAction.OFFLINE_ON if enabled else NaviBeatAction.OFFLINE_OFF)

    def doctor(self) -> DoctorReport:
        name = self._settings.shortcut_name
        checks: list[DoctorCheck] = []
        supported = self._runner.is_supported_platform()
        checks.append(
            DoctorCheck("macOS", supported, "running on macOS" if supported else "not macOS")
        )
        available = supported and self._runner.is_available()
        checks.append(
            DoctorCheck(
                "shortcuts CLI",
                available,
                "/usr/bin/shortcuts is executable" if available else "unavailable or skipped",
            )
        )
        installed = False
        detail = "skipped"
        if available:
            try:
                installed = name in self._runner.list_shortcuts()
                detail = (
                    f"'{name}' is installed"
                    if installed
                    else f"'{name}' not found; import or build it (see docs/SHORTCUT_SPEC.md)"
                )
            except Exception as error:
                logger.warning("doctor could not list shortcuts: %s", type(error).__name__)
                detail = "could not list shortcuts"
        checks.append(DoctorCheck("bridge shortcut", installed, detail))
        return DoctorReport(tuple(checks))

    def _call(self, action: NaviBeatAction) -> Mapping[str, Any]:
        payload = json.dumps({"action": action.value}, separators=(",", ":"))
        raw = self._runner.run(self._settings.shortcut_name, payload)
        data = self._parse(raw)
        if data.get("ok") is not True:
            reason = data.get("error")
            if data.get("ok") is False:
                raise BridgeActionError(reason if isinstance(reason, str) else "unknown reason")
            raise BridgeProtocolError("missing boolean 'ok' field")
        echoed = data.get("action")
        if echoed is not None and echoed != action.value:
            raise BridgeProtocolError("the response is for a different action")
        return data

    @staticmethod
    def _parse(raw: str) -> Mapping[str, Any]:
        text = raw.strip()
        if not text:
            raise BridgeProtocolError("empty response (is the shortcut's last step an output?)")
        try:
            data: object = json.loads(text)
        except json.JSONDecodeError:
            raise BridgeProtocolError("the response is not valid JSON") from None
        if not isinstance(data, dict):
            raise BridgeProtocolError("the response is not a JSON object")
        return {str(key): value for key, value in data.items()}  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]


__all__ = ["AutomixMode", "NaviBeatService"]
