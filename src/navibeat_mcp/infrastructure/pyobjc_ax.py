# pyright: reportMissingImports=false, reportUnknownVariableType=false
# pyright: reportUnknownMemberType=false, reportAttributeAccessIssue=false
# pyright: reportUnknownArgumentType=false, reportUnknownParameterType=false
# pyright: reportMissingTypeStubs=false, reportArgumentType=false
"""The real ``AXApi``: thin wrappers over PyObjC.

PyObjC is imported lazily so the package imports (and its tests run) on any platform.
Only ``AXUIElementCopyAttributeValue`` and ``AXPress`` are used: no CGEvent, no keystrokes.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from functools import cache
from types import SimpleNamespace


def _frameworks() -> SimpleNamespace | None:
    return _load() if sys.platform == "darwin" else None


@cache
def _load() -> SimpleNamespace | None:
    try:
        import ApplicationServices as ax
        from AppKit import NSWorkspace
    except ImportError:
        return None
    return SimpleNamespace(ax=ax, workspace=NSWorkspace)


class PyObjCAXApi:
    """AXApi backed by ApplicationServices."""

    def is_supported_platform(self) -> bool:
        return _frameworks() is not None

    def is_trusted(self) -> bool:
        fw = _frameworks()
        return fw is not None and bool(fw.ax.AXIsProcessTrusted())

    def find_app(self, bundle_id: str) -> object | None:
        fw = _frameworks()
        if fw is None:
            return None
        for app in fw.workspace.sharedWorkspace().runningApplications():
            if app.bundleIdentifier() == bundle_id:
                return fw.ax.AXUIElementCreateApplication(app.processIdentifier())
        return None

    def attribute(self, element: object, name: str) -> object | None:
        fw = _frameworks()
        if fw is None:
            return None
        error, value = fw.ax.AXUIElementCopyAttributeValue(element, name, None)
        return value if error == 0 else None

    def elements(self, element: object, name: str) -> Sequence[object]:
        value = self.attribute(element, name)
        return list(value) if value is not None else []

    def press(self, element: object) -> bool:
        fw = _frameworks()
        return fw is not None and fw.ax.AXUIElementPerformAction(element, "AXPress") == 0
