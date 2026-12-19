"""Boundary between the application and the operating system."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class ShortcutRunner(Protocol):
    """Runs Apple Shortcuts. The single seam where the OS enters the program."""

    def is_supported_platform(self) -> bool:
        """Whether the host can run Apple Shortcuts at all (macOS)."""
        ...

    def is_available(self) -> bool:
        """Whether the shortcuts command line tool exists and is executable."""
        ...

    def list_shortcuts(self) -> Sequence[str]:
        """Names of all installed shortcuts."""
        ...

    def run(self, shortcut_name: str, payload: str) -> str:
        """Run a shortcut with ``payload`` on stdin and return its stdout text."""
        ...
