"""Command line entry point and composition root."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Callable, Sequence

from navibeat_mcp import __version__
from navibeat_mcp.application.audit import audit_app
from navibeat_mcp.application.benchmark import BackendBenchmark, benchmark_backend
from navibeat_mcp.application.service import NaviBeatService
from navibeat_mcp.domain.errors import AppNotFoundError, InvalidConfigError
from navibeat_mcp.domain.models import BackendKind, BridgeSettings, DoctorReport
from navibeat_mcp.infrastructure.factory import create_backend
from navibeat_mcp.infrastructure.macos_inspector import MacOSAppInspector
from navibeat_mcp.infrastructure.pyobjc_ax import PyObjCAXApi
from navibeat_mcp.interface import audit_report, benchmark_report
from navibeat_mcp.interface.config import load_backend_kind, load_settings
from navibeat_mcp.interface.mcp_server import build_server
from navibeat_mcp.interface.setup_guide import render_setup


def _build_service(kind: BackendKind, settings: BridgeSettings) -> NaviBeatService:
    return NaviBeatService(create_backend(kind, settings))


def format_report(report: DoctorReport) -> str:
    lines = [f"[{'ok' if c.ok else 'FAIL'}] {c.name}: {c.detail}" for c in report.checks]
    lines.append("All checks passed." if report.ok else "Some checks failed.")
    return "\n".join(lines)


_COMPARED = (BackendKind.AX, BackendKind.SHORTCUTS)


def _bounded_int(low: int, high: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{text!r} is not an integer") from None
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
        return value

    return parse


def _run_benchmark(args: argparse.Namespace, settings: BridgeSettings) -> int:
    kinds = _COMPARED if args.backend == "all" else (BackendKind(args.backend),)
    results: list[BackendBenchmark] = [
        benchmark_backend(
            create_backend(kind, settings),
            iterations=args.iterations,
            warmup=args.warmup,
            include_mutating=args.include_mutating,
        )
        for kind in kinds
    ]
    print(
        benchmark_report.render_json(results)
        if args.json
        else benchmark_report.render_markdown(results)
    )
    measured = [r for r in results if r.skipped_reason is None]
    healthy = bool(measured) and all(r.operations[0].successes > 0 for r in measured)
    return 0 if healthy else 1


def _run_audit(args: argparse.Namespace) -> int:
    try:
        report = audit_app(MacOSAppInspector(PyObjCAXApi()), args.app)
    except AppNotFoundError as error:
        print(error, file=sys.stderr)
        return 1
    print(audit_report.render_json(report) if args.json else audit_report.render_markdown(report))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="navibeat-mcp", description="MCP server that controls NaviBeat on macOS."
    )
    parser.add_argument("--version", action="version", version=f"navibeat-mcp {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("serve", help="run the MCP server over stdio (default)")
    commands.add_parser("doctor", help="check the local setup")
    audit = commands.add_parser(
        "audit", help="read-only: how can an installed macOS app be controlled?"
    )
    audit.add_argument("app", help="app name (as in /Applications) or path to the .app bundle")
    audit.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    commands.add_parser("setup", help="explain what is missing and how to register the server")
    bench = commands.add_parser(
        "benchmark",
        help="compare backend latency (read-only unless --include-mutating)",
    )
    bench.add_argument("--backend", choices=[*(k.value for k in BackendKind), "all"], default="all")
    bench.add_argument("-n", "--iterations", type=_bounded_int(1, 200), default=20)
    bench.add_argument("--warmup", type=_bounded_int(0, 10), default=2)
    bench.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    bench.add_argument(
        "--include-mutating",
        action="store_true",
        help="also toggle play/pause twice per iteration (brief audio blip, state restored)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    # stdout is reserved for the MCP JSON-RPC stream: every log goes to stderr.
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    if args.command == "audit":
        return _run_audit(args)
    try:
        settings = load_settings(os.environ)
        kind = load_backend_kind(os.environ)
    except InvalidConfigError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2
    if args.command == "benchmark":
        return _run_benchmark(args, settings)
    service = _build_service(kind, settings)
    if args.command == "doctor":
        report = service.doctor()
        print(f"backend: {service.backend_name.value}")
        print(format_report(report))
        return 0 if report.ok else 1
    if args.command == "setup":
        report = service.doctor()
        print(render_setup(report, service.backend_name.value))
        return 0 if report.ok else 1
    build_server(service).run()
    return 0
