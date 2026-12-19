from __future__ import annotations

import json

import anyio
import pytest
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from navibeat_mcp.application.service import NaviBeatService
from navibeat_mcp.domain.errors import BridgeTimeoutError, ShortcutNotFoundError
from navibeat_mcp.domain.models import BridgeSettings
from navibeat_mcp.interface.mcp_server import build_server
from tests.fakes import FakeShortcutRunner

EXPECTED_TOOLS = {
    "get_current_track",
    "play_pause",
    "pause",
    "resume",
    "next_track",
    "previous_track",
    "favorite_current_track",
    "toggle_favorite",
    "shuffle_library",
    "play_favorites",
    "play_up_next",
    "set_automix",
    "set_offline_mode",
    "health_check",
}


def server_for(runner: FakeShortcutRunner):
    return build_server(NaviBeatService(runner, BridgeSettings()))


def call(server: MCPServer, name: str) -> object:
    async def go() -> object:
        return await server.call_tool(name, {})

    return anyio.run(go)


def test_exposes_exactly_the_expected_tools() -> None:
    server = server_for(FakeShortcutRunner())
    tools = anyio.run(server.list_tools)
    assert {t.name for t in tools} == EXPECTED_TOOLS


def test_no_tool_accepts_a_shortcut_name_or_raw_command() -> None:
    tools = anyio.run(server_for(FakeShortcutRunner()).list_tools)
    forbidden = {"shortcut_name", "shortcut", "command", "cmd", "args", "action", "name"}
    for tool in tools:
        assert forbidden.isdisjoint(tool.input_schema.get("properties", {})), tool.name


def test_annotations_are_set_on_every_tool() -> None:
    tools = {t.name: t for t in anyio.run(server_for(FakeShortcutRunner()).list_tools)}
    for tool in tools.values():
        assert tool.annotations is not None
        assert tool.annotations.destructive_hint is False
        assert tool.annotations.open_world_hint is False
    assert tools["get_current_track"].annotations.read_only_hint is True  # type: ignore[union-attr]
    assert tools["health_check"].annotations.read_only_hint is True  # type: ignore[union-attr]
    assert tools["pause"].annotations.idempotent_hint is True  # type: ignore[union-attr]
    assert tools["next_track"].annotations.idempotent_hint is False  # type: ignore[union-attr]


def test_set_automix_schema_is_a_closed_enum() -> None:
    tools = {t.name: t for t in anyio.run(server_for(FakeShortcutRunner()).list_tools)}
    schema = tools["set_automix"].input_schema["properties"]["mode"]
    assert set(schema["enum"]) == {"on", "off", "toggle"}


def test_command_tool_delegates_to_the_service() -> None:
    runner = FakeShortcutRunner()
    call(server_for(runner), "next_track")
    assert json.loads(runner.calls[0][1]) == {"action": "next"}


def test_get_current_track_returns_track() -> None:
    runner = FakeShortcutRunner(output='{"ok":true,"title":"T","artist":"A"}')
    result = call(server_for(runner), "get_current_track")
    assert "T" in repr(result)


def test_domain_errors_become_clean_tool_errors() -> None:
    runner = FakeShortcutRunner(error=ShortcutNotFoundError("NaviBeat Bridge"))
    with pytest.raises(ToolError) as info:
        call(server_for(runner), "pause")
    assert "navibeat-mcp doctor" in str(info.value)


def test_timeout_error_is_actionable() -> None:
    runner = FakeShortcutRunner(error=BridgeTimeoutError("NaviBeat Bridge", 10.0))
    with pytest.raises(ToolError, match="did not finish"):
        call(server_for(runner), "pause")


def test_unexpected_errors_never_leak_details() -> None:
    runner = FakeShortcutRunner(error=RuntimeError("secret /Users/jane/token"))
    with pytest.raises(ToolError) as info:
        call(server_for(runner), "pause")
    assert "secret" not in str(info.value)
    assert "/Users" not in str(info.value)


def test_health_check_reports_status() -> None:
    result = call(server_for(FakeShortcutRunner()), "health_check")
    assert "true" in repr(result).lower()
