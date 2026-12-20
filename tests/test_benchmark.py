from __future__ import annotations

import json

import pytest

from navibeat_mcp.application.benchmark import (
    benchmark_backend,
    percentile,
    returned_fields,
    summarize,
)
from navibeat_mcp.domain.errors import BridgeActionError
from navibeat_mcp.domain.models import (
    BackendKind,
    DoctorCheck,
    NaviBeatAction,
    TrackInfo,
)
from navibeat_mcp.interface.benchmark_report import render_json, render_markdown


class StepClock:
    """Each call advances by the next step, so every timed call lasts a known time."""

    def __init__(self, step: float) -> None:
        self._now = 0.0
        self._step = step
        self._calls = 0

    def __call__(self) -> float:
        self._calls += 1
        if self._calls % 2 == 0:
            self._now += self._step
        return self._now


class ScriptedBackend:
    name = BackendKind.AX

    def __init__(
        self,
        *,
        healthy: bool = True,
        read_failures: int = 0,
        toggle_fails_at: int | None = None,
        supports_toggle: bool = True,
    ) -> None:
        self.healthy = healthy
        self.read_failures = read_failures
        self.toggle_fails_at = toggle_fails_at
        self.toggles = 0
        self._toggle_failed = False
        self.capabilities = frozenset({NaviBeatAction.PLAY_PAUSE} if supports_toggle else ())

    def health_checks(self) -> tuple[DoctorCheck, ...]:
        return (DoctorCheck("Accessibility", self.healthy, "denied at /Users/x/app"),)

    def get_current_track(self) -> TrackInfo:
        if self.read_failures > 0:
            self.read_failures -= 1
            raise BridgeActionError("boom")
        return TrackInfo(title="T", artist="A", album="", audio_format="MP3", backend=self.name)

    def execute_action(self, action: NaviBeatAction) -> None:
        if self.toggle_fails_at == self.toggles and not self._toggle_failed:
            self._toggle_failed = True  # fails once; the restoring toggle then succeeds
            raise BridgeActionError("press refused")
        self.toggles += 1


def test_percentile_is_nearest_rank() -> None:
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    assert percentile(values, 50) == 5.0
    assert percentile(values, 95) == 10.0
    assert percentile([7.0], 95) == 7.0


def test_summarize_empty_is_none() -> None:
    assert summarize([]) is None


def test_returned_fields_skip_empty_and_backend() -> None:
    track = TrackInfo(title="T", artist="A", album="", audio_format="MP3", backend=BackendKind.AX)
    assert returned_fields(track) == ("title", "artist", "audio_format")


def test_read_benchmark_measures_each_iteration() -> None:
    result = benchmark_backend(ScriptedBackend(), iterations=5, warmup=2, clock=StepClock(0.010))
    read = result.operations[0]
    assert (read.attempts, read.successes) == (6, 6)  # 1 cold + 5 measured
    assert read.latency is not None
    assert read.latency.p50_ms == pytest.approx(10.0)
    assert result.fields_returned == ("title", "artist", "audio_format")
    assert len(result.operations) == 1  # read-only by default


def test_read_failures_are_counted_and_do_not_pollute_latency() -> None:
    result = benchmark_backend(
        ScriptedBackend(read_failures=2), iterations=3, warmup=0, clock=StepClock(0.001)
    )
    read = result.operations[0]
    assert (read.attempts, read.successes) == (4, 2)
    assert read.cold_ms is None  # the very first call failed
    assert read.error is not None


def test_unhealthy_backend_is_skipped_with_a_sanitized_reason() -> None:
    result = benchmark_backend(ScriptedBackend(healthy=False), iterations=3)
    assert result.operations == ()
    assert result.skipped_reason is not None
    assert "/Users" not in result.skipped_reason


def test_mutating_toggles_an_even_number_of_times() -> None:
    backend = ScriptedBackend()
    result = benchmark_backend(
        backend, iterations=3, warmup=0, include_mutating=True, clock=StepClock(0.002)
    )
    assert backend.toggles % 2 == 0
    assert result.operations[1].attempts == 6


def test_mutating_failure_restores_the_player() -> None:
    backend = ScriptedBackend(toggle_fails_at=3)  # 3 toggles succeed, the 4th fails
    result = benchmark_backend(backend, iterations=5, warmup=0, include_mutating=True)
    assert backend.toggles == 4  # the odd third flip was undone
    assert result.operations[1].error is not None


def test_mutating_requires_play_pause_support() -> None:
    result = benchmark_backend(
        ScriptedBackend(supports_toggle=False), iterations=2, warmup=0, include_mutating=True
    )
    assert result.operations[1].successes == 0
    assert result.operations[1].error is not None


def test_reports_render_markdown_and_json() -> None:
    results = [
        benchmark_backend(ScriptedBackend(), iterations=2, warmup=0, clock=StepClock(0.005)),
        benchmark_backend(ScriptedBackend(healthy=False), iterations=2),
    ]
    markdown = render_markdown(results)
    assert "| ax | get_current_track | 3/3 |" in markdown
    assert "skipped" in markdown
    data = json.loads(render_json(results))
    assert data[0]["backend"] == "ax"
    assert data[0]["operations"][0]["latency"]["p50_ms"] == pytest.approx(5.0)
