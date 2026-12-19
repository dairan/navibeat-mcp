from __future__ import annotations

import pytest

from navibeat_mcp.domain.errors import (
    AppNotRunningError,
    BridgeActionError,
    PermissionDeniedError,
    PlayerLayoutError,
    WindowNotFoundError,
)
from navibeat_mcp.domain.models import BackendKind, NaviBeatAction
from navibeat_mcp.infrastructure.macos_ax import AccessibilityBackend
from tests.fakes import FakeAXApi

Node = dict[str, object]


def node(role: str, **attrs: object) -> Node:
    return {"AXRole": role, **attrs}


def menu_item(title: str, *, enabled: bool = True) -> Node:
    return {"AXTitle": title, "AXEnabled": enabled}


def build(api: FakeAXApi, *, icon: str = "pause.fill") -> dict[str, Node]:
    items = {
        title: menu_item(title)
        for title in ("Tocar / Pausar", "Próxima", "Alternar AutoMix · ListenBrainz", "Parar")
    }
    controls = {"AXTitle": "Controles", "AXChildren": [{"AXChildren": list(items.values())}]}
    other = {"AXTitle": "Ir", "AXChildren": [{"AXChildren": [menu_item("Próxima")]}]}
    api.menu_bar["AXChildren"] = [other, controls]
    group = node(
        "AXGroup",
        AXChildren=[
            node("AXButton", AXIdentifier=icon),
            node("AXStaticText", AXValue="Like a Prayer"),
            node("AXButton", AXHelp="Mostrar Madonna"),
            node("AXStaticText", AXValue="·"),
            node("AXButton", AXHelp="Mostrar Ray of Light"),
            node("AXStaticText", AXValue="FLAC · 1411 kbps"),
        ],
    )
    api.window["AXChildren"] = [group]
    return items


def backend(api: FakeAXApi) -> AccessibilityBackend:
    return AccessibilityBackend(api)


def test_reads_the_current_track() -> None:
    api = FakeAXApi()
    build(api)
    track = backend(api).get_current_track()
    assert (track.title, track.artist, track.album) == ("Like a Prayer", "Madonna", "Ray of Light")
    assert track.audio_format == "FLAC · 1411 kbps"
    assert track.backend is BackendKind.AX


def test_command_presses_exactly_the_resolved_menu_item() -> None:
    api = FakeAXApi()
    items = build(api)
    backend(api).execute_action(NaviBeatAction.NEXT)
    assert api.pressed == [items["Próxima"]]


def test_automix_toggle_presses_the_dynamic_title_item() -> None:
    api = FakeAXApi()
    items = build(api)
    backend(api).execute_action(NaviBeatAction.TOGGLE_AUTOMIX)
    assert api.pressed == [items["Alternar AutoMix · ListenBrainz"]]


@pytest.mark.parametrize(
    ("icon", "action", "presses"),
    [
        ("pause.fill", NaviBeatAction.PAUSE, 1),
        ("play.fill", NaviBeatAction.PAUSE, 0),
        ("play.fill", NaviBeatAction.RESUME, 1),
        ("pause.fill", NaviBeatAction.RESUME, 0),
    ],
)
def test_pause_and_resume_are_idempotent(icon: str, action: NaviBeatAction, presses: int) -> None:
    api = FakeAXApi()
    items = build(api, icon=icon)
    backend(api).execute_action(action)
    assert api.pressed == [items["Tocar / Pausar"]] * presses


def test_missing_permission_is_reported_before_anything_else() -> None:
    api = FakeAXApi(trusted=False)
    with pytest.raises(PermissionDeniedError):
        backend(api).get_current_track()
    with pytest.raises(PermissionDeniedError):
        backend(api).execute_action(NaviBeatAction.NEXT)
    assert api.pressed == []


def test_app_not_running() -> None:
    with pytest.raises(AppNotRunningError):
        backend(FakeAXApi(running=False)).get_current_track()


def test_no_window() -> None:
    api = FakeAXApi()
    api.app["AXWindows"] = []
    with pytest.raises(WindowNotFoundError):
        backend(api).get_current_track()


def test_changed_layout_is_a_clear_error() -> None:
    api = FakeAXApi()
    build(api)
    api.window["AXChildren"] = [node("AXGroup", AXChildren=[])]
    with pytest.raises(PlayerLayoutError):
        backend(api).get_current_track()


def test_missing_menu_item_and_disabled_item_and_refused_press() -> None:
    api = FakeAXApi()
    items = build(api)
    with pytest.raises(PlayerLayoutError):
        backend(api).execute_action(NaviBeatAction.VOLUME_UP)
    items["Parar"]["AXEnabled"] = False
    with pytest.raises(BridgeActionError):
        backend(api).execute_action(NaviBeatAction.STOP)
    api.press_result = False
    with pytest.raises(BridgeActionError):
        backend(api).execute_action(NaviBeatAction.NEXT)


def test_capabilities_exclude_what_only_shortcuts_can_do() -> None:
    caps = backend(FakeAXApi()).capabilities
    assert NaviBeatAction.VOLUME_UP in caps
    assert NaviBeatAction.PAUSE in caps
    assert NaviBeatAction.OFFLINE_ON not in caps
    assert NaviBeatAction.SHUFFLE_LIBRARY not in caps
    assert NaviBeatAction.GET_CURRENT_TRACK not in caps


def test_health_checks_all_green_and_degrade_gracefully() -> None:
    api = FakeAXApi()
    build(api)
    assert all(c.ok for c in backend(api).health_checks())
    api.trusted = False
    checks = backend(api).health_checks()
    assert [c.ok for c in checks] == [True, False, False, False]
    assert "SECURITY.md" in checks[1].detail
