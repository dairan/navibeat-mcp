"""Backend that reads and controls NaviBeat through the macOS Accessibility API.

It never moves the mouse or types: commands press menu items (``AXPress``), which works
while NaviBeat is in the background. The low-level macOS calls live behind ``AXApi``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from navibeat_mcp.domain.errors import (
    AppNotRunningError,
    BridgeActionError,
    DomainError,
    PermissionDeniedError,
    PlayerLayoutError,
    WindowNotFoundError,
)
from navibeat_mcp.domain.models import BackendKind, DoctorCheck, NaviBeatAction, TrackInfo
from navibeat_mcp.infrastructure.ax_parsing import (
    CONTROLS_MENUS,
    MENU_ACTIONS,
    ROLE_BUTTON,
    AXNode,
    MenuEntry,
    normalize,
    parse_player_bar,
    play_state,
    resolve_menu_item,
)

BUNDLE_ID = "app.navibeat.NaviBeatApp"
_ROLE_GROUP = "AXGroup"
_CAPABILITIES = MENU_ACTIONS | {NaviBeatAction.PAUSE, NaviBeatAction.RESUME}


class AXApi(Protocol):
    """The macOS Accessibility calls the backend needs. Elements are opaque handles."""

    def is_supported_platform(self) -> bool: ...

    def is_trusted(self) -> bool: ...

    def find_app(self, bundle_id: str) -> object | None: ...

    def attribute(self, element: object, name: str) -> object | None: ...

    def elements(self, element: object, name: str) -> Sequence[object]: ...

    def press(self, element: object) -> bool: ...


class AccessibilityBackend:
    """NaviBeatBackend implemented with ``AXUIElement``."""

    def __init__(self, api: AXApi, bundle_id: str = BUNDLE_ID) -> None:
        self._api = api
        self._bundle_id = bundle_id

    @property
    def name(self) -> BackendKind:
        return BackendKind.AX

    @property
    def capabilities(self) -> frozenset[NaviBeatAction]:
        return frozenset(_CAPABILITIES)

    def get_current_track(self) -> TrackInfo:
        bar = parse_player_bar(self._player_nodes(self._app()))
        return TrackInfo(
            title=bar.title,
            artist=bar.artist,
            album=bar.album,
            audio_format=bar.audio_format,
            automix_source=bar.automix_source,
            backend=BackendKind.AX,
        )

    def execute_action(self, action: NaviBeatAction) -> None:
        app = self._app()
        if action in (NaviBeatAction.PAUSE, NaviBeatAction.RESUME):
            # Pause and resume are idempotent: read the play/pause icon, press only if needed.
            playing = play_state(self._player_nodes(app))
            if playing is None:
                raise PlayerLayoutError("the play/pause button was not found")
            if playing == (action is NaviBeatAction.RESUME):
                return
            action = NaviBeatAction.PLAY_PAUSE
        entry = resolve_menu_item(action, self._menu_entries(app))
        if entry is None:
            raise PlayerLayoutError(f"the menu item for '{action.value}' was not found")
        if not entry.enabled:
            raise BridgeActionError(f"'{action.value}' is not available right now")
        if not self._api.press(entry.ref):
            raise BridgeActionError("macOS refused the request")

    def health_checks(self) -> tuple[DoctorCheck, ...]:
        supported = self._api.is_supported_platform()
        checks = [DoctorCheck("macOS", supported, "running on macOS" if supported else "not macOS")]
        trusted = supported and self._api.is_trusted()
        checks.append(
            DoctorCheck(
                "Accessibility permission",
                trusted,
                "granted"
                if trusted
                else "not granted; see SECURITY.md (restart the app after granting)",
            )
        )
        app = self._api.find_app(self._bundle_id) if trusted else None
        checks.append(
            DoctorCheck(
                "NaviBeat running",
                app is not None,
                "found" if app is not None else "not running (or skipped)",
            )
        )
        readable, detail = False, "skipped"
        if app is not None:
            try:
                parse_player_bar(self._player_nodes(app))
                readable, detail = True, "player bar readable"
            except DomainError as error:
                detail = str(error)
        checks.append(DoctorCheck("player bar", readable, detail))
        return tuple(checks)

    def _app(self) -> object:
        if not self._api.is_trusted():
            raise PermissionDeniedError
        app = self._api.find_app(self._bundle_id)
        if app is None:
            raise AppNotRunningError
        return app

    def _text(self, element: object, name: str) -> str:
        value = self._api.attribute(element, name)
        return value if isinstance(value, str) else ""

    def _node(self, element: object) -> AXNode:
        return AXNode(
            role=self._text(element, "AXRole"),
            title=self._text(element, "AXTitle"),
            value=self._text(element, "AXValue"),
            help=self._text(element, "AXHelp"),
            identifier=self._text(element, "AXIdentifier"),
        )

    def _player_nodes(self, app: object) -> list[AXNode]:
        windows = self._api.elements(app, "AXWindows")
        if not windows:
            raise WindowNotFoundError
        # Shallow on purpose: only the direct children of the window's hosting group.
        for child in self._api.elements(windows[0], "AXChildren"):
            if self._text(child, "AXRole") == _ROLE_GROUP:
                return [self._node(item) for item in self._api.elements(child, "AXChildren")]
        raise PlayerLayoutError("the player area was not found")

    def _menu_entries(self, app: object) -> list[MenuEntry]:
        bar = self._api.attribute(app, "AXMenuBar")
        entries: list[MenuEntry] = []
        for top in self._api.elements(bar, "AXChildren") if bar is not None else ():
            menu = self._text(top, "AXTitle")
            if normalize(menu) not in CONTROLS_MENUS:
                continue
            for submenu in self._api.elements(top, "AXChildren"):
                for item in self._api.elements(submenu, "AXChildren"):
                    title = self._text(item, "AXTitle")
                    if title:
                        enabled = self._api.attribute(item, "AXEnabled") is True
                        entries.append(MenuEntry(menu, title, enabled, item))
        return entries


__all__ = ["BUNDLE_ID", "ROLE_BUTTON", "AXApi", "AccessibilityBackend"]
