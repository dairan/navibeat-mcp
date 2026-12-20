from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

from navibeat_mcp.domain.errors import UnsupportedActionError
from navibeat_mcp.domain.models import (
    BackendKind,
    BridgeSettings,
    DoctorCheck,
    NaviBeatAction,
    TrackInfo,
)
from navibeat_mcp.infrastructure.composite_backend import CompositeBackend
from navibeat_mcp.infrastructure.factory import create_backend

A = NaviBeatAction


class RecordingBackend:
    def __init__(self, name: BackendKind, caps: set[NaviBeatAction]) -> None:
        self.name = name
        self.capabilities = frozenset(caps)
        self.executed: list[NaviBeatAction] = []

    def health_checks(self) -> tuple[DoctorCheck, ...]:
        return (DoctorCheck("thing", True, "ok"),)

    def get_current_track(self) -> TrackInfo:
        return TrackInfo(title=self.name.value, artist="", backend=self.name)

    def execute_action(self, action: NaviBeatAction) -> None:
        self.executed.append(action)


def make() -> tuple[CompositeBackend, RecordingBackend, RecordingBackend]:
    primary = RecordingBackend(BackendKind.AX, {A.PAUSE, A.NEXT})
    extras = RecordingBackend(BackendKind.SHORTCUTS, {A.NEXT, A.SHUFFLE_LIBRARY})
    return CompositeBackend(primary, extras), primary, extras


def test_capabilities_are_the_union() -> None:
    backend, _, _ = make()
    assert backend.capabilities == {A.PAUSE, A.NEXT, A.SHUFFLE_LIBRARY}
    assert backend.name is BackendKind.HYBRID


def test_primary_wins_when_both_support_an_action() -> None:
    backend, primary, extras = make()
    backend.execute_action(A.NEXT)
    assert (primary.executed, extras.executed) == ([A.NEXT], [])


def test_only_missing_actions_go_to_extras() -> None:
    backend, primary, extras = make()
    backend.execute_action(A.SHUFFLE_LIBRARY)
    assert (primary.executed, extras.executed) == ([], [A.SHUFFLE_LIBRARY])


def test_unknown_action_is_rejected() -> None:
    backend, _, _ = make()
    with pytest.raises(UnsupportedActionError):
        backend.execute_action(A.VOLUME_UP)


def test_track_comes_from_the_primary() -> None:
    backend, _, _ = make()
    assert backend.get_current_track().title == "ax"


def test_health_checks_are_labelled_by_backend() -> None:
    backend, _, _ = make()
    assert [c.name for c in backend.health_checks()] == ["ax: thing", "shortcuts: thing"]


def test_factory_builds_hybrid() -> None:
    backend = create_backend(BackendKind.HYBRID, BridgeSettings())
    assert backend.name is BackendKind.HYBRID
    assert {A.SHUFFLE_LIBRARY, A.PLAY_FAVORITES, A.OFFLINE_ON} <= backend.capabilities
    assert A.PLAY_PAUSE in backend.capabilities  # from the AX menu


def _load_generator() -> Any:
    path = Path(__file__).resolve().parent.parent / "shortcuts" / "build_shortcut.py"
    spec = importlib.util.spec_from_file_location("build_shortcut", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _intent_names(*, full: bool) -> list[str]:
    actions: list[dict[str, Any]] = _load_generator().workflow(full=full)["WFWorkflowActions"]
    identifiers = [str(a["WFWorkflowActionIdentifier"]) for a in actions]
    return [i.rsplit(".", 1)[-1] for i in identifiers if i.startswith("app.navibeat")]


def test_extras_shortcut_has_only_what_ax_cannot_do() -> None:
    names = _intent_names(full=False)
    assert len(names) == 7
    assert "GetCurrentTrackIntent" not in names
    assert "TogglePlaybackIntent" not in names


def test_full_shortcut_keeps_every_action() -> None:
    assert len(_intent_names(full=True)) == 15
