"""Concrete ShortcutRunner backed by /usr/bin/shortcuts.

This is the only module allowed to touch subprocess, shutil or sys.platform.
Arguments are always passed as a list (never through a shell).
"""

from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import IO

from navibeat_mcp.domain.errors import (
    BridgeProtocolError,
    BridgeTimeoutError,
    ShortcutNotFoundError,
    UnsupportedOSError,
)

SHORTCUTS_EXECUTABLE = "/usr/bin/shortcuts"
DEFAULT_MAX_OUTPUT_BYTES = 64 * 1024
_READ_CHUNK = 4096
_NOT_FOUND_MARKERS = ("couldn't find", "could not find", "not found")

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _Completed:
    returncode: int
    stdout: bytes
    stderr: bytes


class _Overflow(Exception):
    """A child process produced more output than allowed."""


def _kill_group(proc: subprocess.Popen[bytes]) -> None:
    """Kill the child and anything it spawned (it runs in its own session)."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError):
        proc.kill()


def _drain(
    stream: IO[bytes],
    limit: int,
    sink: list[bytes],
    overflow: threading.Event,
    on_overflow: Callable[[], None],
) -> None:
    """Read ``stream`` until EOF, killing the child once ``limit`` bytes are exceeded."""
    total = 0
    while True:
        chunk = stream.read(_READ_CHUNK)
        if not chunk:
            return
        total += len(chunk)
        if total > limit:
            overflow.set()
            on_overflow()
            return
        sink.append(chunk)


class MacOSShortcutRunner:
    """Runs shortcuts through the macOS ``shortcuts`` CLI with hard limits."""

    def __init__(
        self,
        timeout_seconds: float,
        *,
        max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
        executable: str = SHORTCUTS_EXECUTABLE,
        platform: str | None = None,
    ) -> None:
        self._timeout = timeout_seconds
        self._max_output = max_output_bytes
        self._executable = executable
        self._platform = sys.platform if platform is None else platform

    def is_supported_platform(self) -> bool:
        return self._platform == "darwin"

    def is_available(self) -> bool:
        return shutil.which(self._executable) is not None

    def list_shortcuts(self) -> Sequence[str]:
        completed = self._execute(["list"], b"", name="list")
        if completed.returncode != 0:
            raise BridgeProtocolError(f"'shortcuts list' exited with code {completed.returncode}")
        text = completed.stdout.decode("utf-8", errors="replace")
        return [line.strip() for line in text.splitlines() if line.strip()]

    def run(self, shortcut_name: str, payload: str) -> str:
        completed = self._execute(
            ["run", shortcut_name, "-i", "-"], payload.encode("utf-8"), name=shortcut_name
        )
        if completed.returncode != 0:
            stderr = completed.stderr.decode("utf-8", errors="replace").lower()
            logger.warning("shortcut exited with code %s", completed.returncode)
            if any(marker in stderr for marker in _NOT_FOUND_MARKERS):
                raise ShortcutNotFoundError(shortcut_name)
            raise BridgeProtocolError(f"the shortcut exited with code {completed.returncode}")
        return completed.stdout.decode("utf-8", errors="replace")

    def _execute(self, args: list[str], stdin_data: bytes, *, name: str) -> _Completed:
        if not self.is_supported_platform():
            raise UnsupportedOSError
        if not self.is_available():
            raise BridgeProtocolError("the macOS 'shortcuts' command line tool was not found")
        try:
            return self._spawn([self._executable, *args], stdin_data, name=name)
        except _Overflow:
            raise BridgeProtocolError(
                f"output exceeded the {self._max_output // 1024} KB limit"
            ) from None

    def _spawn(self, argv: list[str], stdin_data: bytes, *, name: str) -> _Completed:
        proc = subprocess.Popen(  # noqa: S603 - fixed executable, list argv, shell is never used
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        assert proc.stdin is not None  # noqa: S101 - guaranteed by stdin=PIPE
        assert proc.stdout is not None  # noqa: S101
        assert proc.stderr is not None  # noqa: S101
        overflow = threading.Event()

        def kill() -> None:
            _kill_group(proc)

        out: list[bytes] = []
        err: list[bytes] = []
        readers = [
            threading.Thread(
                target=_drain,
                args=(stream, self._max_output, sink, overflow, kill),
                daemon=True,
            )
            for stream, sink in ((proc.stdout, out), (proc.stderr, err))
        ]
        for reader in readers:
            reader.start()
        try:
            try:
                proc.stdin.write(stdin_data)
                proc.stdin.close()
            except BrokenPipeError:
                pass
            try:
                proc.wait(timeout=self._timeout)
            except subprocess.TimeoutExpired:
                kill()
                proc.wait()
                raise BridgeTimeoutError(name, self._timeout) from None
        finally:
            if proc.poll() is None:
                kill()
                proc.wait()
            for reader in readers:
                reader.join(timeout=2.0)
            for stream in (proc.stdout, proc.stderr):
                stream.close()
        if overflow.is_set():
            raise _Overflow
        return _Completed(proc.returncode, b"".join(out), b"".join(err))
