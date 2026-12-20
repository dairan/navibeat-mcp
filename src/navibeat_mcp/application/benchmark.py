"""Latency benchmark of a backend. Pure logic: the clock is injected."""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, fields

from navibeat_mcp.domain.errors import DomainError, sanitize_reason
from navibeat_mcp.domain.models import BackendKind, NaviBeatAction, TrackInfo
from navibeat_mcp.ports.backend import NaviBeatBackend

Clock = Callable[[], float]

_READ_OPERATION = "get_current_track"
_TOGGLE_OPERATION = "play_pause (twice per iteration, state restored)"
# Fields of TrackInfo that describe the backend, not the track.
_NON_TRACK_FIELDS = frozenset({"backend"})


@dataclass(frozen=True, slots=True)
class LatencyStats:
    """Latency of the successful calls, in milliseconds."""

    min_ms: float
    p50_ms: float
    p95_ms: float
    max_ms: float


@dataclass(frozen=True, slots=True)
class OperationBenchmark:
    """Result of repeating one operation."""

    name: str
    attempts: int
    successes: int
    cold_ms: float | None
    latency: LatencyStats | None
    error: str | None


@dataclass(frozen=True, slots=True)
class BackendBenchmark:
    """Result for one backend; ``skipped_reason`` is set when it could not run."""

    backend: BackendKind
    operations: tuple[OperationBenchmark, ...]
    fields_returned: tuple[str, ...]
    skipped_reason: str | None = None


def percentile(sorted_values: list[float], percent: float) -> float:
    """Nearest-rank percentile of an already sorted, non-empty list."""
    rank = max(1, math.ceil(percent / 100 * len(sorted_values)))
    return sorted_values[rank - 1]


def summarize(samples_ms: list[float]) -> LatencyStats | None:
    if not samples_ms:
        return None
    ordered = sorted(samples_ms)
    return LatencyStats(
        min_ms=ordered[0],
        p50_ms=percentile(ordered, 50),
        p95_ms=percentile(ordered, 95),
        max_ms=ordered[-1],
    )


def returned_fields(track: TrackInfo) -> tuple[str, ...]:
    """Names of the track fields the backend actually filled in."""
    return tuple(
        field.name
        for field in fields(track)
        if field.name not in _NON_TRACK_FIELDS and getattr(track, field.name) not in (None, "")
    )


def _timed(call: Callable[[], object], clock: Clock) -> tuple[float | None, str | None]:
    """Run ``call`` once: (elapsed ms, None) on success, (None, reason) on failure."""
    started = clock()
    try:
        call()
    except DomainError as error:
        return None, sanitize_reason(str(error))
    return (clock() - started) * 1000, None


class _Collector:
    """Accumulates the samples of one operation."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.samples: list[float] = []
        self.attempts = 0
        self.cold_ms: float | None = None
        self.error: str | None = None

    def record(self, elapsed: float | None, error: str | None) -> None:
        if self.attempts == 0:
            self.cold_ms = elapsed
        self.attempts += 1
        if elapsed is not None:
            self.samples.append(elapsed)
        elif self.error is None:
            self.error = error

    def result(self) -> OperationBenchmark:
        return OperationBenchmark(
            name=self.name,
            attempts=self.attempts,
            successes=len(self.samples),
            cold_ms=self.cold_ms,
            latency=summarize(self.samples),
            error=self.error,
        )


def _benchmark_read(
    backend: NaviBeatBackend, iterations: int, warmup: int, clock: Clock
) -> tuple[OperationBenchmark, tuple[str, ...]]:
    collector = _Collector(_READ_OPERATION)
    last_track: TrackInfo | None = None

    def read() -> None:
        nonlocal last_track
        last_track = backend.get_current_track()

    collector.record(*_timed(read, clock))
    for _ in range(warmup):
        _timed(read, clock)
    for _ in range(iterations):
        collector.record(*_timed(read, clock))
    names = returned_fields(last_track) if last_track is not None else ()
    return collector.result(), names


def _benchmark_toggle(
    backend: NaviBeatBackend, iterations: int, clock: Clock
) -> OperationBenchmark:
    """Toggle play/pause twice per iteration so the player ends where it started."""
    collector = _Collector(_TOGGLE_OPERATION)
    if NaviBeatAction.PLAY_PAUSE not in backend.capabilities:
        collector.error = "play_pause is not supported by this backend"
        return collector.result()

    def toggle() -> None:
        backend.execute_action(NaviBeatAction.PLAY_PAUSE)

    toggled = 0  # successful toggles, to know whether the player is left flipped
    for _ in range(iterations * 2):
        elapsed, error = _timed(toggle, clock)
        collector.record(elapsed, error)
        if elapsed is None:
            break
        toggled += 1
    if toggled % 2 == 1:
        _timed(toggle, clock)  # undo the last flip; its failure is already unrecoverable
    return collector.result()


def benchmark_backend(
    backend: NaviBeatBackend,
    *,
    iterations: int,
    warmup: int = 2,
    include_mutating: bool = False,
    clock: Clock = time.perf_counter,
) -> BackendBenchmark:
    """Measure ``backend``; read-only unless ``include_mutating`` is set."""
    failed = [check for check in backend.health_checks() if not check.ok]
    if failed:
        reason = sanitize_reason(f"{failed[0].name}: {failed[0].detail}")
        return BackendBenchmark(backend.name, (), (), skipped_reason=reason)
    read, names = _benchmark_read(backend, iterations, warmup, clock)
    operations = [read]
    if include_mutating:
        operations.append(_benchmark_toggle(backend, iterations, clock))
    return BackendBenchmark(backend.name, tuple(operations), names)


__all__ = [
    "BackendBenchmark",
    "Clock",
    "LatencyStats",
    "OperationBenchmark",
    "benchmark_backend",
    "percentile",
    "returned_fields",
    "summarize",
]
