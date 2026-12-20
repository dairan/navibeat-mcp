"""Use case: find out how well an app can be controlled, without touching it."""

from __future__ import annotations

from navibeat_mcp.domain.audit import AuditReport
from navibeat_mcp.domain.errors import AppNotFoundError
from navibeat_mcp.ports.inspector import AppInspector


def audit_app(inspector: AppInspector, query: str) -> AuditReport:
    """Run the four read-only checks, from most to least semantic."""
    app = inspector.resolve(query)
    if app is None:
        raise AppNotFoundError(query)
    return AuditReport(
        app=app,
        findings=(
            inspector.check_scripting(app),
            inspector.check_app_intents(app),
            inspector.check_url_scheme(app),
            inspector.check_accessibility(app),
        ),
    )
