"""Deterministic test doubles. No macOS or NaviBeat needed."""

from __future__ import annotations

from collections.abc import Sequence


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
