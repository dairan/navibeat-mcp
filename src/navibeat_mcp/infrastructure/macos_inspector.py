"""AppInspector for macOS: reads bundle metadata, asks ``sdef`` and probes Accessibility.

Everything here is read-only: it never launches, clicks or scripts the audited app.
"""

from __future__ import annotations

import json
import plistlib
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from navibeat_mcp.domain.audit import AppIdentity, AuditLevel, LevelFinding
from navibeat_mcp.infrastructure.macos_ax import AXApi

SDEF_EXECUTABLE = "/usr/bin/sdef"
SDEF_TIMEOUT_SECONDS = 10.0
_MAX_SDEF_BYTES = 4 * 1024 * 1024
_MAX_INTENTS_FILE_BYTES = 8 * 1024 * 1024
_SAMPLE = 5

SdefReader = Callable[[Path], str | None]


def default_search_dirs() -> tuple[Path, ...]:
    return (
        Path("/Applications"),
        Path("/System/Applications"),
        Path("/Applications/Utilities"),
        Path.home() / "Applications",
    )


def read_sdef(app_path: Path) -> str | None:
    """Return the app's scripting dictionary as XML text, or None if it has none."""
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell, path comes from a located bundle
            [SDEF_EXECUTABLE, str(app_path)],
            capture_output=True,
            timeout=SDEF_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    return done.stdout[:_MAX_SDEF_BYTES].decode("utf-8", errors="replace")


def _finding(level: AuditLevel, available: bool, detail: str) -> LevelFinding:
    return LevelFinding(level=level, available=available, detail=detail)


class MacOSAppInspector:
    """Inspects apps found in ``search_dirs`` (or given by path)."""

    def __init__(
        self,
        ax: AXApi,
        *,
        search_dirs: Sequence[Path] | None = None,
        sdef_reader: SdefReader = read_sdef,
    ) -> None:
        self._ax = ax
        self._dirs = tuple(search_dirs) if search_dirs is not None else default_search_dirs()
        self._read_sdef = sdef_reader
        self._paths: dict[str, Path] = {}

    def resolve(self, query: str) -> AppIdentity | None:
        path = self._locate(query.strip())
        if path is None:
            return None
        info = self._plist(path)
        bundle_id = info.get("CFBundleIdentifier")
        if not isinstance(bundle_id, str) or not bundle_id:
            return None
        name = info.get("CFBundleDisplayName") or info.get("CFBundleName") or path.stem
        self._paths[bundle_id] = path
        return AppIdentity(name=str(name), bundle_id=bundle_id)

    def check_scripting(self, app: AppIdentity) -> LevelFinding:
        level = AuditLevel.SCRIPTING
        path = self._paths.get(app.bundle_id)
        if path is None:
            return _finding(level, False, "app path unknown")
        xml = self._read_sdef(path)
        if xml is None or "<dictionary" not in xml:
            return _finding(level, False, "no AppleScript dictionary (sdef fails)")
        commands = xml.count("<command ")
        classes = xml.count("<class ")
        return _finding(
            level,
            True,
            f"scripting dictionary found ({commands} commands, {classes} classes inline)",
        )

    def check_app_intents(self, app: AppIdentity) -> LevelFinding:
        level = AuditLevel.APP_INTENTS
        path = self._paths.get(app.bundle_id)
        if path is None:
            return _finding(level, False, "app path unknown")
        metadata = path / "Contents" / "Resources" / "Metadata.appintents" / "extract.actionsdata"
        try:
            if metadata.stat().st_size > _MAX_INTENTS_FILE_BYTES:
                return _finding(level, False, "App Intents metadata is unexpectedly large")
            data: object = json.loads(metadata.read_text("utf-8"))
        except (OSError, ValueError):
            return _finding(level, False, "no App Intents metadata in the bundle")
        actions = data.get("actions") if isinstance(data, dict) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        if not isinstance(actions, dict) or not actions:
            return _finding(level, False, "App Intents metadata lists no actions")
        names = sorted(str(key) for key in actions)  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
        sample = ", ".join(names[:_SAMPLE]) + (", ..." if len(names) > _SAMPLE else "")
        return _finding(level, True, f"{len(names)} actions: {sample}")

    def check_url_scheme(self, app: AppIdentity) -> LevelFinding:
        level = AuditLevel.URL_SCHEME
        path = self._paths.get(app.bundle_id)
        if path is None:
            return _finding(level, False, "app path unknown")
        schemes: list[str] = []
        types = self._plist(path).get("CFBundleURLTypes")
        for entry in types if isinstance(types, list) else []:  # pyright: ignore[reportUnknownVariableType]
            declared = entry.get("CFBundleURLSchemes") if isinstance(entry, dict) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
            if isinstance(declared, list):
                schemes.extend(str(item) for item in declared)  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
        if not schemes:
            return _finding(level, False, "no URL scheme declared")
        return _finding(level, True, f"schemes: {', '.join(schemes)} (one-way: no return value)")

    def check_accessibility(self, app: AppIdentity) -> LevelFinding:
        level = AuditLevel.ACCESSIBILITY
        if not self._ax.is_supported_platform():
            return _finding(level, False, "not macOS")
        if not self._ax.is_trusted():
            return _finding(level, False, "this process has no Accessibility permission")
        handle = self._ax.find_app(app.bundle_id)
        if handle is None:
            return _finding(level, False, "app is not running: open it and audit again")
        menus = list(self._ax.elements(self._menu_bar(handle), "AXChildren"))
        items = sum(
            len(self._ax.elements(submenu, "AXChildren"))
            for menu in menus
            for submenu in self._ax.elements(menu, "AXChildren")
        )
        windows = len(self._ax.elements(handle, "AXWindows"))
        if not menus:
            return _finding(level, False, f"no readable menu bar ({windows} window(s))")
        return _finding(
            level,
            True,
            f"{len(menus)} menus, {items} menu entries, {windows} window(s); read-only probe only"
            " (apps drawing their own canvas expose little beyond menus)",
        )

    def _menu_bar(self, handle: object) -> object:
        bar = self._ax.attribute(handle, "AXMenuBar")
        return bar if bar is not None else handle

    def _locate(self, query: str) -> Path | None:
        if not query:
            return None
        direct = Path(query).expanduser()
        if direct.suffix == ".app" and direct.is_dir():
            return direct
        wanted = (query.removesuffix(".app") + ".app").casefold()
        for directory in self._dirs:
            try:
                for candidate in directory.iterdir():
                    if candidate.name.casefold() == wanted and candidate.is_dir():
                        return candidate
            except OSError:
                continue
        return None

    @staticmethod
    def _plist(app_path: Path) -> dict[str, object]:
        try:
            with (app_path / "Contents" / "Info.plist").open("rb") as handle:
                loaded: object = plistlib.load(handle)
        except (OSError, plistlib.InvalidFileException, ValueError):
            return {}
        return {str(k): v for k, v in loaded.items()} if isinstance(loaded, dict) else {}  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType, reportUnknownMemberType]
