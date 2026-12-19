"""Backend that drives NaviBeat through the ``NaviBeat Bridge`` Apple shortcut."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from typing import Any

from navibeat_mcp.domain.errors import BridgeActionError, BridgeProtocolError
from navibeat_mcp.domain.models import (
    BackendKind,
    BridgeSettings,
    DoctorCheck,
    NaviBeatAction,
    TrackInfo,
)
from navibeat_mcp.ports.runner import ShortcutRunner

logger = logging.getLogger(__name__)

# What the bundled router shortcut implements (docs/SHORTCUT_SPEC.md).
_CAPABILITIES = frozenset(
    {
        NaviBeatAction.PLAY_PAUSE,
        NaviBeatAction.PAUSE,
        NaviBeatAction.RESUME,
        NaviBeatAction.NEXT,
        NaviBeatAction.PREVIOUS,
        NaviBeatAction.FAVORITE,
        NaviBeatAction.TOGGLE_FAVORITE,
        NaviBeatAction.SHUFFLE_LIBRARY,
        NaviBeatAction.PLAY_FAVORITES,
        NaviBeatAction.PLAY_NEXT_TRACK,
        NaviBeatAction.AUTOMIX_ON,
        NaviBeatAction.AUTOMIX_OFF,
        NaviBeatAction.TOGGLE_AUTOMIX,
        NaviBeatAction.OFFLINE_ON,
        NaviBeatAction.OFFLINE_OFF,
    }
)


class ShortcutsBackend:
    """Sends ``{"action": ...}`` to the router shortcut and interprets its JSON answer."""

    def __init__(self, runner: ShortcutRunner, settings: BridgeSettings) -> None:
        self._runner = runner
        self._settings = settings

    @property
    def name(self) -> BackendKind:
        return BackendKind.SHORTCUTS

    @property
    def capabilities(self) -> frozenset[NaviBeatAction]:
        return _CAPABILITIES

    def get_current_track(self) -> TrackInfo:
        data = self._call(NaviBeatAction.GET_CURRENT_TRACK)
        title = data.get("title")
        artist = data.get("artist", "")
        album = data.get("album")
        if not isinstance(title, str) or not title:
            raise BridgeProtocolError("missing 'title' in the track response")
        if not isinstance(artist, str):
            raise BridgeProtocolError("'artist' must be a string")
        return TrackInfo(
            title=title,
            artist=artist,
            album=album if isinstance(album, str) else None,
            backend=BackendKind.SHORTCUTS,
        )

    def execute_action(self, action: NaviBeatAction) -> None:
        self._call(action)

    def health_checks(self) -> tuple[DoctorCheck, ...]:
        name = self._settings.shortcut_name
        supported = self._runner.is_supported_platform()
        available = supported and self._runner.is_available()
        checks = [
            DoctorCheck("macOS", supported, "running on macOS" if supported else "not macOS"),
            DoctorCheck(
                "shortcuts CLI",
                available,
                "/usr/bin/shortcuts is executable" if available else "unavailable or skipped",
            ),
        ]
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
        return tuple(checks)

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
