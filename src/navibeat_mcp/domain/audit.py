"""Models for ``navibeat-mcp audit``: how an app can be controlled, best layer first."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AuditLevel(StrEnum):
    """Control layers, ordered from most to least semantic. Vision is the implicit last resort."""

    SCRIPTING = "scripting"  # AppleScript / JXA dictionary (sdef)
    APP_INTENTS = "app_intents"  # actions the app publishes to Shortcuts
    URL_SCHEME = "url_scheme"  # one-way deep links
    ACCESSIBILITY = "accessibility"  # AXUIElement: menus and controls


@dataclass(frozen=True, slots=True)
class AppIdentity:
    """The app being audited."""

    name: str
    bundle_id: str


@dataclass(frozen=True, slots=True)
class LevelFinding:
    """What one layer offers for the app."""

    level: AuditLevel
    available: bool
    detail: str


@dataclass(frozen=True, slots=True)
class AuditReport:
    """All findings for one app, in the order of ``AuditLevel``."""

    app: AppIdentity
    findings: tuple[LevelFinding, ...]

    @property
    def recommended(self) -> AuditLevel | None:
        """The most semantic layer that is available, or None (then only vision is left)."""
        for finding in self.findings:
            if finding.available:
                return finding.level
        return None
