from __future__ import annotations

from navibeat_mcp.domain.models import BackendKind, BridgeSettings
from navibeat_mcp.infrastructure.factory import choose_kind, create_backend
from tests.fakes import FakeShortcutRunner


def test_hybrid_when_the_shortcut_is_installed() -> None:
    assert choose_kind(FakeShortcutRunner(), BridgeSettings()) is BackendKind.HYBRID


def test_ax_when_the_shortcut_is_missing() -> None:
    runner = FakeShortcutRunner(shortcuts=("Something Else",))
    assert choose_kind(runner, BridgeSettings()) is BackendKind.AX


def test_ax_when_shortcuts_is_unavailable_or_not_macos() -> None:
    assert choose_kind(FakeShortcutRunner(available=False), BridgeSettings()) is BackendKind.AX
    assert choose_kind(FakeShortcutRunner(supported=False), BridgeSettings()) is BackendKind.AX


def test_ax_when_listing_fails() -> None:
    runner = FakeShortcutRunner(error=RuntimeError("boom"))
    assert choose_kind(runner, BridgeSettings()) is BackendKind.AX


def test_custom_shortcut_name_is_respected() -> None:
    runner = FakeShortcutRunner(shortcuts=("My Bridge",))
    assert choose_kind(runner, BridgeSettings(shortcut_name="My Bridge")) is BackendKind.HYBRID
    assert choose_kind(runner, BridgeSettings()) is BackendKind.AX


def test_auto_never_leaks_as_a_backend_name() -> None:
    backend = create_backend(BackendKind.AUTO, BridgeSettings())
    assert backend.name in (BackendKind.AX, BackendKind.HYBRID)
