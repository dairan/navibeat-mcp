"""Composition helper: picks the backend named in the configuration."""

from __future__ import annotations

import logging

from navibeat_mcp.domain.models import BackendKind, BridgeSettings
from navibeat_mcp.infrastructure.composite_backend import CompositeBackend
from navibeat_mcp.infrastructure.macos_ax import AccessibilityBackend
from navibeat_mcp.infrastructure.macos_shortcuts import MacOSShortcutRunner
from navibeat_mcp.infrastructure.pyobjc_ax import PyObjCAXApi
from navibeat_mcp.infrastructure.shortcuts_backend import ShortcutsBackend
from navibeat_mcp.ports.backend import NaviBeatBackend
from navibeat_mcp.ports.runner import ShortcutRunner

logger = logging.getLogger(__name__)


def choose_kind(runner: ShortcutRunner, settings: BridgeSettings) -> BackendKind:
    """``hybrid`` when the bridge shortcut is installed, ``ax`` otherwise. Never raises."""
    try:
        installed = (
            runner.is_supported_platform()
            and runner.is_available()
            and settings.shortcut_name in runner.list_shortcuts()
        )
    except Exception as error:
        logger.warning("auto: could not list shortcuts (%s); using ax", type(error).__name__)
        return BackendKind.AX
    return BackendKind.HYBRID if installed else BackendKind.AX


def _runner(settings: BridgeSettings) -> MacOSShortcutRunner:
    return MacOSShortcutRunner(timeout_seconds=settings.timeout_seconds)


def create_backend(kind: BackendKind, settings: BridgeSettings) -> NaviBeatBackend:
    if kind is BackendKind.AUTO:
        kind = choose_kind(_runner(settings), settings)
        logger.info("auto backend: using %s", kind.value)
    if kind is BackendKind.SHORTCUTS:
        return ShortcutsBackend(_runner(settings), settings)
    accessibility = AccessibilityBackend(PyObjCAXApi())
    if kind is BackendKind.HYBRID:
        return CompositeBackend(accessibility, ShortcutsBackend(_runner(settings), settings))
    return accessibility
