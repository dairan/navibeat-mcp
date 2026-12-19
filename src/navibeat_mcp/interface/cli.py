"""Command line entry point and composition root."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Sequence

from navibeat_mcp import __version__
from navibeat_mcp.application.service import NaviBeatService
from navibeat_mcp.domain.errors import InvalidConfigError
from navibeat_mcp.domain.models import BackendKind, BridgeSettings, DoctorReport
from navibeat_mcp.infrastructure.factory import create_backend
from navibeat_mcp.interface.config import load_backend_kind, load_settings
from navibeat_mcp.interface.mcp_server import build_server


def _build_service(kind: BackendKind, settings: BridgeSettings) -> NaviBeatService:
    return NaviBeatService(create_backend(kind, settings))


def format_report(report: DoctorReport) -> str:
    lines = [f"[{'ok' if c.ok else 'FAIL'}] {c.name}: {c.detail}" for c in report.checks]
    lines.append("All checks passed." if report.ok else "Some checks failed.")
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="navibeat-mcp", description="MCP server that controls NaviBeat on macOS."
    )
    parser.add_argument("--version", action="version", version=f"navibeat-mcp {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("serve", help="run the MCP server over stdio (default)")
    commands.add_parser("doctor", help="check the local setup")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    # stdout is reserved for the MCP JSON-RPC stream: every log goes to stderr.
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    try:
        settings = load_settings(os.environ)
        kind = load_backend_kind(os.environ)
    except InvalidConfigError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2
    service = _build_service(kind, settings)
    if args.command == "doctor":
        report = service.doctor()
        print(f"backend: {service.backend_name.value}")
        print(format_report(report))
        return 0 if report.ok else 1
    build_server(service).run()
    return 0
