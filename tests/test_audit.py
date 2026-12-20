from __future__ import annotations

import json
import plistlib
from collections.abc import Sequence
from pathlib import Path

import pytest

from navibeat_mcp.application.audit import audit_app
from navibeat_mcp.domain.audit import AppIdentity, AuditLevel, AuditReport, LevelFinding
from navibeat_mcp.domain.errors import AppNotFoundError
from navibeat_mcp.infrastructure.macos_inspector import MacOSAppInspector
from navibeat_mcp.interface.audit_report import render_json, render_markdown
from navibeat_mcp.interface.cli import main

APP = AppIdentity(name="Demo", bundle_id="com.example.demo")


def finding(level: AuditLevel, *, available: bool) -> LevelFinding:
    return LevelFinding(level, available, "x")


def report(*available: AuditLevel) -> AuditReport:
    return AuditReport(
        APP, tuple(finding(level, available=level in available) for level in AuditLevel)
    )


def test_recommendation_is_the_most_semantic_available_layer() -> None:
    assert report(AuditLevel.ACCESSIBILITY, AuditLevel.URL_SCHEME).recommended is (
        AuditLevel.URL_SCHEME
    )
    assert report(*AuditLevel).recommended is AuditLevel.SCRIPTING
    assert report().recommended is None


class StubInspector:
    def __init__(self, app: AppIdentity | None) -> None:
        self.app = app

    def resolve(self, query: str) -> AppIdentity | None:
        return self.app

    def check_scripting(self, app: AppIdentity) -> LevelFinding:
        return finding(AuditLevel.SCRIPTING, available=False)

    def check_app_intents(self, app: AppIdentity) -> LevelFinding:
        return finding(AuditLevel.APP_INTENTS, available=True)

    def check_url_scheme(self, app: AppIdentity) -> LevelFinding:
        return finding(AuditLevel.URL_SCHEME, available=False)

    def check_accessibility(self, app: AppIdentity) -> LevelFinding:
        return finding(AuditLevel.ACCESSIBILITY, available=True)


def test_audit_runs_the_four_checks_in_order() -> None:
    result = audit_app(StubInspector(APP), "demo")
    assert [f.level for f in result.findings] == list(AuditLevel)
    assert result.recommended is AuditLevel.APP_INTENTS


def test_audit_of_a_missing_app_raises() -> None:
    with pytest.raises(AppNotFoundError):
        audit_app(StubInspector(None), "nope")


def test_renderers() -> None:
    markdown = render_markdown(report(AuditLevel.APP_INTENTS))
    assert "| app_intents | yes |" in markdown
    assert "Recommended: app_intents" in markdown
    assert "Recommended: none" in render_markdown(report())
    data = json.loads(render_json(report(AuditLevel.URL_SCHEME)))
    assert data["recommended"] == "url_scheme"
    assert data["app"]["bundle_id"] == "com.example.demo"


class FakeAX:
    def __init__(self, *, trusted: bool = True, running: bool = True) -> None:
        self.trusted = trusted
        self.running = running

    def is_supported_platform(self) -> bool:
        return True

    def is_trusted(self) -> bool:
        return self.trusted

    def find_app(self, bundle_id: str) -> object | None:
        return "app" if self.running else None

    def attribute(self, element: object, name: str) -> object | None:
        return "menubar" if name == "AXMenuBar" else None

    def elements(self, element: object, name: str) -> Sequence[object]:
        if element == "app":
            return ["window"] if name == "AXWindows" else []
        if element == "menubar":
            return ["File", "Edit"]
        if element in ("File", "Edit"):
            return [f"{element}-menu"]
        return ["a", "b", "c"]  # the entries of each submenu

    def press(self, element: object) -> bool:
        return False


def make_bundle(
    root: Path,
    *,
    schemes: Sequence[str] = (),
    intents: Sequence[str] = (),
    bundle_id: str | None = "com.example.demo",
) -> Path:
    app = root / "Demo.app"
    (app / "Contents").mkdir(parents=True)
    info: dict[str, object] = {"CFBundleName": "Demo"}
    if bundle_id:
        info["CFBundleIdentifier"] = bundle_id
    if schemes:
        info["CFBundleURLTypes"] = [{"CFBundleURLSchemes": list(schemes)}]
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(info))
    if intents:
        meta = app / "Contents" / "Resources" / "Metadata.appintents"
        meta.mkdir(parents=True)
        (meta / "extract.actionsdata").write_text(
            json.dumps({"actions": {name: {} for name in intents}})
        )
    return app


def inspector(
    root: Path, *, sdef: str | None = None, ax: FakeAX | None = None
) -> MacOSAppInspector:
    return MacOSAppInspector(ax or FakeAX(), search_dirs=[root], sdef_reader=lambda _path: sdef)


def test_resolve_by_name_case_insensitive_and_by_path(tmp_path: Path) -> None:
    app = make_bundle(tmp_path)
    found = inspector(tmp_path).resolve("demo")
    assert found == AppIdentity("Demo", "com.example.demo")
    assert inspector(Path("/nonexistent")).resolve(str(app)) == found
    assert inspector(tmp_path).resolve("other") is None


def test_bundle_without_identifier_is_not_resolved(tmp_path: Path) -> None:
    make_bundle(tmp_path, bundle_id=None)
    assert inspector(tmp_path).resolve("Demo") is None


def test_url_scheme_and_app_intents_come_from_the_bundle(tmp_path: Path) -> None:
    make_bundle(tmp_path, schemes=["demo"], intents=["PlayIntent", "PauseIntent"])
    probe = inspector(tmp_path)
    app = probe.resolve("Demo")
    assert app is not None
    schemes = probe.check_url_scheme(app)
    assert schemes.available
    assert "demo" in schemes.detail
    intents = probe.check_app_intents(app)
    assert intents.available
    assert intents.detail.startswith("2 actions")


def test_missing_metadata_is_reported_not_raised(tmp_path: Path) -> None:
    make_bundle(tmp_path)
    probe = inspector(tmp_path)
    app = probe.resolve("Demo")
    assert app is not None
    assert not probe.check_url_scheme(app).available
    assert not probe.check_app_intents(app).available
    assert not probe.check_scripting(app).available


def test_scripting_uses_the_sdef_output(tmp_path: Path) -> None:
    make_bundle(tmp_path)
    xml = '<dictionary><command name="a"/><command name="b"/><class name="c"/></dictionary>'
    probe = inspector(tmp_path, sdef=xml)
    app = probe.resolve("Demo")
    assert app is not None
    result = probe.check_scripting(app)
    assert result.available
    assert "2 commands" in result.detail


def test_accessibility_counts_menus_and_entries(tmp_path: Path) -> None:
    make_bundle(tmp_path)
    probe = inspector(tmp_path)
    app = probe.resolve("Demo")
    assert app is not None
    result = probe.check_accessibility(app)
    assert result.available
    assert "2 menus, 6 menu entries, 1 window(s)" in result.detail


@pytest.mark.parametrize(
    ("ax", "needle"),
    [
        (FakeAX(trusted=False), "no Accessibility permission"),
        (FakeAX(running=False), "not running"),
    ],
)
def test_accessibility_explains_why_it_is_unavailable(
    tmp_path: Path, ax: FakeAX, needle: str
) -> None:
    make_bundle(tmp_path)
    probe = inspector(tmp_path, ax=ax)
    app = probe.resolve("Demo")
    assert app is not None
    result = probe.check_accessibility(app)
    assert not result.available
    assert needle in result.detail


def test_cli_audit_of_a_missing_app_exits_with_one(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["audit", "Definitely Not Installed 12345"]) == 1
    assert "Could not find an app" in capsys.readouterr().err
