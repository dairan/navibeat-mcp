"""Composition helper: picks the backend named in the configuration."""

from __future__ import annotations

from navibeat_mcp.domain.models import BackendKind, BridgeSettings
from navibeat_mcp.infrastructure.macos_ax import AccessibilityBackend
from navibeat_mcp.infrastructure.macos_shortcuts import MacOSShortcutRunner
from navibeat_mcp.infrastructure.pyobjc_ax import PyObjCAXApi
from navibeat_mcp.infrastructure.shortcuts_backend import ShortcutsBackend
from navibeat_mcp.ports.backend import NaviBeatBackend


def create_backend(kind: BackendKind, settings: BridgeSettings) -> NaviBeatBackend:
    if kind is BackendKind.SHORTCUTS:
        runner = MacOSShortcutRunner(timeout_seconds=settings.timeout_seconds)
        return ShortcutsBackend(runner, settings)
    return AccessibilityBackend(PyObjCAXApi())
