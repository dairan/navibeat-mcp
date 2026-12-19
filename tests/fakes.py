"""Deterministic test doubles. No macOS or NaviBeat needed."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast


class FakeShortcutRunner:
    """In-memory ShortcutRunner that records calls and replays canned output."""

    def __init__(
        self,
        *,
        output: str = '{"ok":true}',
        shortcuts: Sequence[str] = ("NaviBeat Bridge",),
        supported: bool = True,
        available: bool = True,
        error: Exception | None = None,
    ) -> None:
        self.output = output
        self.shortcuts = list(shortcuts)
        self.supported = supported
        self.available = available
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def is_supported_platform(self) -> bool:
        return self.supported

    def is_available(self) -> bool:
        return self.available

    def list_shortcuts(self) -> Sequence[str]:
        if self.error is not None:
            raise self.error
        return self.shortcuts

    def run(self, shortcut_name: str, payload: str) -> str:
        self.calls.append((shortcut_name, payload))
        if self.error is not None:
            raise self.error
        return self.output


class FakeAXApi:
    """In-memory AXApi: a tree of dicts stands in for NaviBeat's accessibility tree."""

    def __init__(self, *, trusted: bool = True, running: bool = True) -> None:
        self.trusted = trusted
        self.running = running
        self.pressed: list[object] = []
        self.press_result = True
        self.menu_bar: dict[str, object] = {"AXChildren": []}
        self.window: dict[str, object] = {"AXChildren": []}
        self.app: dict[str, object] = {
            "AXWindows": [self.window],
            "AXMenuBar": self.menu_bar,
        }

    def is_supported_platform(self) -> bool:
        return True

    def is_trusted(self) -> bool:
        return self.trusted

    def find_app(self, bundle_id: str) -> object | None:
        return self.app if self.running else None

    def attribute(self, element: object, name: str) -> object | None:
        assert isinstance(element, dict)
        tree = cast("dict[str, object]", element)
        return tree.get(name)

    def elements(self, element: object, name: str) -> Sequence[object]:
        value = self.attribute(element, name)
        return list(cast("list[object]", value)) if isinstance(value, list) else []

    def press(self, element: object) -> bool:
        self.pressed.append(element)
        return self.press_result
