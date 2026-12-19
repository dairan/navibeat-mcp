"""Runner tests: mocked Popen for argv/limits, plus real child processes via fake CLIs."""

from __future__ import annotations

import io
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

from navibeat_mcp.domain.errors import (
    BridgeProtocolError,
    BridgeTimeoutError,
    ShortcutNotFoundError,
    UnsupportedOSError,
)
from navibeat_mcp.infrastructure import macos_shortcuts
from navibeat_mcp.infrastructure.macos_shortcuts import MacOSShortcutRunner

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX shell")


class FakeProc:
    def __init__(self, stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0) -> None:
        self.stdin = io.BytesIO()
        self.stdout = io.BytesIO(stdout)
        self.stderr = io.BytesIO(stderr)
        self.returncode = returncode
        self.pid = 0
        self._stdin_close = self.stdin.close
        self.stdin.close = lambda: None  # type: ignore[method-assign]  # keep buffer readable

    def wait(self, timeout: float | None = None) -> int:
        return self.returncode

    def poll(self) -> int:
        return self.returncode

    def kill(self) -> None:  # pragma: no cover - not reached with FakeProc
        pass


def fake_cli(tmp_path: Path, body: str) -> str:
    script = tmp_path / "shortcuts"
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def fake_which(cmd: str) -> str:
    return cmd


def test_run_uses_list_argv_and_pipes_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    proc = FakeProc(stdout=b'{"ok":true}')

    def popen(argv: list[str], **kwargs: Any) -> FakeProc:
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return proc

    monkeypatch.setattr(macos_shortcuts.subprocess, "Popen", popen)
    monkeypatch.setattr(macos_shortcuts.shutil, "which", fake_which)
    runner = MacOSShortcutRunner(5.0, platform="darwin")
    assert runner.run("NaviBeat Bridge", '{"action":"next"}') == '{"ok":true}'
    assert captured["argv"] == [
        "/usr/bin/shortcuts",
        "run",
        "NaviBeat Bridge",
        "-i",
        "-",
    ]
    assert "shell" not in captured["kwargs"]
    assert proc.stdin.getvalue() == b'{"action":"next"}'


def test_refuses_to_run_off_macos() -> None:
    runner = MacOSShortcutRunner(5.0, platform="linux")
    assert not runner.is_supported_platform()
    with pytest.raises(UnsupportedOSError):
        runner.run("x", "{}")
    with pytest.raises(UnsupportedOSError):
        runner.list_shortcuts()


def test_missing_executable_is_reported() -> None:
    runner = MacOSShortcutRunner(5.0, executable="/nonexistent/shortcuts", platform="darwin")
    assert not runner.is_available()
    with pytest.raises(BridgeProtocolError):
        runner.run("x", "{}")


@posix_only
def test_real_process_roundtrip(tmp_path: Path) -> None:
    exe = fake_cli(tmp_path, 'cat; test "$1" = run || exit 9')
    runner = MacOSShortcutRunner(5.0, executable=exe, platform="darwin")
    assert runner.is_available()
    assert runner.run("Bridge", '{"action":"pause"}') == '{"action":"pause"}'


@posix_only
def test_list_shortcuts_parses_lines(tmp_path: Path) -> None:
    exe = fake_cli(tmp_path, "printf 'One\\n\\n  NaviBeat Bridge \\n'")
    runner = MacOSShortcutRunner(5.0, executable=exe, platform="darwin")
    assert runner.list_shortcuts() == ["One", "NaviBeat Bridge"]


@posix_only
def test_timeout_kills_the_child(tmp_path: Path) -> None:
    exe = fake_cli(tmp_path, "sleep 30")
    runner = MacOSShortcutRunner(0.3, executable=exe, platform="darwin")
    with pytest.raises(BridgeTimeoutError):
        runner.run("Bridge", "{}")


@posix_only
def test_stdout_limit_is_enforced(tmp_path: Path) -> None:
    exe = fake_cli(tmp_path, "head -c 200000 /dev/zero | tr '\\0' x")
    runner = MacOSShortcutRunner(5.0, max_output_bytes=1024, executable=exe, platform="darwin")
    with pytest.raises(BridgeProtocolError, match="limit"):
        runner.run("Bridge", "{}")


@posix_only
def test_stderr_limit_is_enforced(tmp_path: Path) -> None:
    exe = fake_cli(tmp_path, "head -c 200000 /dev/zero | tr '\\0' x >&2")
    runner = MacOSShortcutRunner(5.0, max_output_bytes=1024, executable=exe, platform="darwin")
    with pytest.raises(BridgeProtocolError, match="limit"):
        runner.run("Bridge", "{}")


@posix_only
def test_missing_shortcut_is_recognized(tmp_path: Path) -> None:
    exe = fake_cli(tmp_path, "echo \"Error: Couldn't find shortcut '$2'\" >&2; exit 1")
    runner = MacOSShortcutRunner(5.0, executable=exe, platform="darwin")
    with pytest.raises(ShortcutNotFoundError) as info:
        runner.run("Ghost", "{}")
    assert "navibeat-mcp doctor" in str(info.value)


@posix_only
def test_nonzero_exit_does_not_leak_stderr(tmp_path: Path) -> None:
    exe = fake_cli(tmp_path, "echo 'secret /Users/jane/stuff' >&2; exit 3")
    runner = MacOSShortcutRunner(5.0, executable=exe, platform="darwin")
    with pytest.raises(BridgeProtocolError) as info:
        runner.run("Bridge", "{}")
    assert "/Users" not in str(info.value)
    assert "3" in str(info.value)
