"""Renders an audit as Markdown or JSON."""

from __future__ import annotations

import json
from dataclasses import asdict

from navibeat_mcp.domain.audit import AuditReport


def render_markdown(report: AuditReport) -> str:
    lines = [
        f"# Audit: {report.app.name} ({report.app.bundle_id})",
        "",
        "| layer | available | detail |",
        "|---|---|---|",
        *(
            f"| {f.level.value} | {'yes' if f.available else 'no'} | {f.detail} |"
            for f in report.findings
        ),
        "",
    ]
    best = report.recommended
    if best is None:
        lines.append(
            "Recommended: none. Only screenshots and clicks are left; avoid them if you can."
        )
    else:
        lines.append(f"Recommended: {best.value} (the most semantic layer available).")
    lines.append("Layers are listed from most to least semantic. This audit only reads.")
    return "\n".join(lines)


def render_json(report: AuditReport) -> str:
    data = asdict(report)
    data["recommended"] = report.recommended.value if report.recommended else None
    return json.dumps(data, indent=2)
