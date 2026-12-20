"""Text for ``navibeat-mcp setup``: what is missing and how to register the server."""

from __future__ import annotations

from navibeat_mcp.domain.models import DoctorReport

_SOURCE = "git+https://github.com/dairan/navibeat-mcp@v0.2.1"
_COMMAND = f"uvx --from {_SOURCE} navibeat-mcp"

# (substring of a failed check's name, what to do about it)
_FIXES: tuple[tuple[str, str], ...] = (
    ("macOS", "navibeat-mcp only runs on macOS."),
    (
        "Accessibility permission",
        "Grant Accessibility to the app that launches the server (your MCP client or terminal) "
        "in System Settings > Privacy & Security > Accessibility (on some macOS versions it is "
        "called 'Device Control & Data Access'), then restart that app.",
    ),
    ("NaviBeat running", "Open NaviBeat."),
    ("player bar", "Start a track in NaviBeat: the player bar is hidden while nothing is loaded."),
    (
        "shortcut",
        "Optional, for extra actions (favorite, shuffle library, play favorites, offline, "
        "AutoMix on/off): import shortcuts/NaviBeat Bridge.shortcut and choose 'Add'.",
    ),
)

_CLAUDE_CODE = f"claude mcp add navibeat -e NAVIBEAT_TIMEOUT_SECONDS=30 -- {_COMMAND}"

_JSON = """{
  "mcpServers": {
    "navibeat": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/dairan/navibeat-mcp@v0.2.1", "navibeat-mcp"],
      "env": { "NAVIBEAT_TIMEOUT_SECONDS": "30" }
    }
  }
}"""


def next_steps(report: DoctorReport) -> list[str]:
    """One instruction per failed check, without repeats."""
    steps: list[str] = []
    for check in report.checks:
        if check.ok:
            continue
        for needle, advice in _FIXES:
            if needle.lower() in check.name.lower() and advice not in steps:
                steps.append(advice)
                break
    return steps


def render_setup(report: DoctorReport, backend: str) -> str:
    lines = [f"Backend that will run: {backend}", ""]
    steps = next_steps(report)
    if steps:
        lines.append("To do:")
        lines.extend(f"  {number}. {text}" for number, text in enumerate(steps, 1))
    else:
        lines.append("Everything is ready.")
    lines += [
        "",
        "Register the server (this command changes nothing by itself):",
        "",
        "  Claude Code:",
        f"    {_CLAUDE_CODE}",
        "",
        "  Claude Desktop, Cursor and other clients (add to their MCP config file):",
        *(f"    {line}" for line in _JSON.splitlines()),
        "",
        "Leave NAVIBEAT_BACKEND unset: it defaults to 'auto' (ax, plus the shortcut if installed).",
    ]
    return "\n".join(lines)
