"""Seam between the audit use case and what the OS can tell about an app."""

from __future__ import annotations

from typing import Protocol

from navibeat_mcp.domain.audit import AppIdentity, LevelFinding


class AppInspector(Protocol):
    """Read-only questions about an installed app. The ``check_*`` methods never raise."""

    def resolve(self, query: str) -> AppIdentity | None:
        """Find an installed app by name or path; None when it does not exist."""
        ...

    def check_scripting(self, app: AppIdentity) -> LevelFinding: ...

    def check_app_intents(self, app: AppIdentity) -> LevelFinding: ...

    def check_url_scheme(self, app: AppIdentity) -> LevelFinding: ...

    def check_accessibility(self, app: AppIdentity) -> LevelFinding: ...
