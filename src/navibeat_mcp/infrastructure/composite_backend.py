"""Backend that reads and controls through one backend and borrows the rest from another."""

from __future__ import annotations

from navibeat_mcp.domain.errors import UnsupportedActionError
from navibeat_mcp.domain.models import BackendKind, DoctorCheck, NaviBeatAction, TrackInfo
from navibeat_mcp.ports.backend import NaviBeatBackend


class CompositeBackend:
    """``primary`` handles everything it supports; ``extras`` only what ``primary`` cannot.

    The primary backend reads the track, so a slow or intrusive extras backend is never on
    the hot path.
    """

    def __init__(self, primary: NaviBeatBackend, extras: NaviBeatBackend) -> None:
        self._primary = primary
        self._extras = extras
        self._borrowed = extras.capabilities - primary.capabilities

    @property
    def name(self) -> BackendKind:
        return BackendKind.HYBRID

    @property
    def capabilities(self) -> frozenset[NaviBeatAction]:
        return self._primary.capabilities | self._borrowed

    def health_checks(self) -> tuple[DoctorCheck, ...]:
        return (
            *self._labelled(self._primary),
            *self._labelled(self._extras),
        )

    def get_current_track(self) -> TrackInfo:
        return self._primary.get_current_track()

    def execute_action(self, action: NaviBeatAction) -> None:
        if action in self._primary.capabilities:
            self._primary.execute_action(action)
        elif action in self._borrowed:
            self._extras.execute_action(action)
        else:
            raise UnsupportedActionError(action.value, self.name.value)

    @staticmethod
    def _labelled(backend: NaviBeatBackend) -> tuple[DoctorCheck, ...]:
        prefix = backend.name.value
        return tuple(
            DoctorCheck(f"{prefix}: {c.name}", c.ok, c.detail) for c in backend.health_checks()
        )
