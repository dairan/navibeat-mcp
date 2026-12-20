"""Renders benchmark results as Markdown or JSON."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict

from navibeat_mcp.application.benchmark import BackendBenchmark, OperationBenchmark

_HEADER = (
    "| backend | operation | ok | cold ms | min | p50 | p95 | max |\n"
    "|---|---|---|---|---|---|---|---|"
)


def _ms(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def _row(backend: BackendBenchmark, op: OperationBenchmark) -> str:
    latency = op.latency
    cells = (
        backend.backend.value,
        op.name,
        f"{op.successes}/{op.attempts}",
        _ms(op.cold_ms),
        _ms(latency.min_ms if latency else None),
        _ms(latency.p50_ms if latency else None),
        _ms(latency.p95_ms if latency else None),
        _ms(latency.max_ms if latency else None),
    )
    return "| " + " | ".join(cells) + " |"


def render_markdown(results: Sequence[BackendBenchmark]) -> str:
    lines = [_HEADER]
    notes: list[str] = []
    for backend in results:
        name = backend.backend.value
        if backend.skipped_reason is not None:
            notes.append(f"- {name}: skipped ({backend.skipped_reason})")
            continue
        lines.extend(_row(backend, op) for op in backend.operations)
        notes.append(f"- {name} returns: {', '.join(backend.fields_returned) or 'nothing'}")
        notes.extend(f"- {name} {op.name}: {op.error}" for op in backend.operations if op.error)
    return "\n".join([*lines, "", "All times in milliseconds.", *notes])


def render_json(results: Sequence[BackendBenchmark]) -> str:
    return json.dumps([asdict(result) for result in results], indent=2)
