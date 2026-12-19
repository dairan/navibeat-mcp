from __future__ import annotations

import pytest

from navibeat_mcp.domain.errors import InvalidConfigError, sanitize_reason
from navibeat_mcp.domain.models import (
    BridgeSettings,
    DoctorCheck,
    DoctorReport,
    NaviBeatAction,
)


def test_default_settings_are_valid() -> None:
    settings = BridgeSettings()
    assert settings.shortcut_name == "NaviBeat Bridge"
    assert settings.timeout_seconds == 10.0


@pytest.mark.parametrize(
    "name",
    [
        "",
        "-evil",
        " leading",
        "a/b",
        "a\\b",
        "bad\nname",
        "tab\tname",
        "trailing\n",
        "x" * 65,
        "../etc",
        "semi;colon",
        "$(id)",
    ],
)
def test_rejects_unsafe_shortcut_names(name: str) -> None:
    with pytest.raises(InvalidConfigError):
        BridgeSettings(shortcut_name=name)


@pytest.mark.parametrize("name", ["NaviBeat Bridge", "a", "Bridge_v2.1-test", "x" * 64])
def test_accepts_safe_shortcut_names(name: str) -> None:
    assert BridgeSettings(shortcut_name=name).shortcut_name == name


@pytest.mark.parametrize("timeout", [0.0, 0.99, 30.01, 1e9, -1.0])
def test_rejects_out_of_range_timeouts(timeout: float) -> None:
    with pytest.raises(InvalidConfigError):
        BridgeSettings(timeout_seconds=timeout)


@pytest.mark.parametrize("timeout", [1.0, 10.0, 30.0])
def test_accepts_boundary_timeouts(timeout: float) -> None:
    assert BridgeSettings(timeout_seconds=timeout).timeout_seconds == timeout


def test_action_allowlist_is_closed() -> None:
    assert {a.value for a in NaviBeatAction} == {
        "get_current_track",
        "play_pause",
        "pause",
        "resume",
        "next",
        "previous",
        "favorite",
        "toggle_favorite",
        "shuffle_library",
        "play_favorites",
        "play_next_track",
        "automix_on",
        "automix_off",
        "toggle_automix",
        "offline_on",
        "offline_off",
    }
    with pytest.raises(ValueError, match="rm -rf"):
        NaviBeatAction("rm -rf")


def test_doctor_report_ok_only_when_every_check_passes() -> None:
    good = DoctorCheck("a", True, "")
    bad = DoctorCheck("b", False, "")
    assert DoctorReport((good,)).ok
    assert not DoctorReport((good, bad)).ok


def test_sanitize_reason_redacts_paths_controls_and_length() -> None:
    text = sanitize_reason("failed at /Users/jane/Music/x.m4a\x1b[31m now")
    assert "/Users" not in text
    assert "<path>" in text
    assert "\x1b" not in text
    assert len(sanitize_reason("y" * 1000)) <= 200
    assert sanitize_reason("and/or fine") == "and/or fine"
