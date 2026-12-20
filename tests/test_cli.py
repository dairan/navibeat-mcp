from __future__ import annotations

import pytest

from navibeat_mcp import __version__
from navibeat_mcp.domain.errors import InvalidConfigError
from navibeat_mcp.domain.models import DoctorCheck, DoctorReport
from navibeat_mcp.interface.cli import format_report, main
from navibeat_mcp.interface.config import load_settings


def test_load_settings_defaults_and_overrides() -> None:
    assert load_settings({}).shortcut_name == "NaviBeat Bridge"
    settings = load_settings(
        {"NAVIBEAT_SHORTCUT_NAME": "My Bridge", "NAVIBEAT_TIMEOUT_SECONDS": "5"}
    )
    assert (settings.shortcut_name, settings.timeout_seconds) == ("My Bridge", 5.0)


@pytest.mark.parametrize(
    "env",
    [
        {"NAVIBEAT_SHORTCUT_NAME": "-rf"},
        {"NAVIBEAT_TIMEOUT_SECONDS": "abc"},
        {"NAVIBEAT_TIMEOUT_SECONDS": "999"},
    ],
)
def test_load_settings_rejects_bad_values(env: dict[str, str]) -> None:
    with pytest.raises(InvalidConfigError):
        load_settings(env)


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_invalid_config_exits_nonzero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NAVIBEAT_SHORTCUT_NAME", "-bad")
    assert main(["doctor"]) == 2
    assert "Configuration error" in capsys.readouterr().err


def test_doctor_fails_off_macos(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("NAVIBEAT_SHORTCUT_NAME", raising=False)
    monkeypatch.setenv("NAVIBEAT_BACKEND", "shortcuts")
    monkeypatch.setattr("sys.platform", "linux")
    assert main(["doctor"]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_format_report() -> None:
    text = format_report(DoctorReport((DoctorCheck("a", True, "fine"),)))
    assert "[ok] a: fine" in text
    assert "All checks passed." in text


def test_backend_defaults_to_auto_and_accepts_the_others() -> None:
    from navibeat_mcp.domain.models import BackendKind
    from navibeat_mcp.interface.config import load_backend_kind

    assert load_backend_kind({}) is BackendKind.AUTO
    assert load_backend_kind({"NAVIBEAT_BACKEND": "hybrid"}) is BackendKind.HYBRID
    assert load_backend_kind({"NAVIBEAT_BACKEND": " Shortcuts "}) is BackendKind.SHORTCUTS


@pytest.mark.parametrize("value", ["", "applescript", "ax;rm"])
def test_unknown_backend_is_rejected(value: str) -> None:
    from navibeat_mcp.interface.config import load_backend_kind

    with pytest.raises(InvalidConfigError):
        load_backend_kind({"NAVIBEAT_BACKEND": value})


def test_benchmark_rejects_out_of_range_iterations(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["benchmark", "--iterations", "0"])
    assert exit_info.value.code == 2
    assert "between 1 and 200" in capsys.readouterr().err


def test_benchmark_off_macos_reports_skipped_and_exits_nonzero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.platform", "linux")
    assert main(["benchmark", "--backend", "shortcuts", "--iterations", "1"]) == 1
    assert "skipped" in capsys.readouterr().out
