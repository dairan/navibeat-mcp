from __future__ import annotations

import pytest

from navibeat_mcp.domain.models import DoctorCheck, DoctorReport
from navibeat_mcp.interface.cli import main
from navibeat_mcp.interface.setup_guide import next_steps, render_setup


def report(*failed: str) -> DoctorReport:
    names = ["ax: Accessibility permission", "ax: NaviBeat running", "shortcuts: bridge shortcut"]
    return DoctorReport(tuple(DoctorCheck(n, n not in failed, "detail") for n in names))


def test_ready_setup_has_no_steps() -> None:
    assert next_steps(report()) == []
    assert "Everything is ready." in render_setup(report(), "ax")


def test_each_failed_check_maps_to_one_instruction() -> None:
    steps = next_steps(report("ax: Accessibility permission", "ax: NaviBeat running"))
    assert len(steps) == 2
    assert "restart that app" in steps[0]
    assert steps[1] == "Open NaviBeat."


def test_missing_shortcut_is_presented_as_optional() -> None:
    (step,) = next_steps(report("shortcuts: bridge shortcut"))
    assert step.startswith("Optional")


def test_render_includes_client_snippets_and_changes_nothing() -> None:
    text = render_setup(report(), "hybrid")
    assert "claude mcp add navibeat" in text
    assert '"mcpServers"' in text
    assert "changes nothing" in text


def test_setup_command_prints_and_returns_a_status(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NAVIBEAT_BACKEND", "shortcuts")
    monkeypatch.setattr("sys.platform", "linux")
    assert main(["setup"]) == 1
    out = capsys.readouterr().out
    assert "To do:" in out
    assert "only runs on macOS" in out
