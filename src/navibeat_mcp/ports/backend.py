"""The seam between the application and whatever controls NaviBeat."""

from __future__ import annotations

from typing import Protocol

from navibeat_mcp.domain.models import (
    BackendKind,
    DoctorCheck,
    NaviBeatAction,
    TrackInfo,
)


class NaviBeatBackend(Protocol):
    """A way of reading and controlling NaviBeat (Accessibility or Shortcuts)."""

    @property
    def name(self) -> BackendKind:
        """Which backend this is."""
        ...

    @property
    def capabilities(self) -> frozenset[NaviBeatAction]:
        """Command actions this backend can perform (never GET_CURRENT_TRACK)."""
        ...

    def health_checks(self) -> tuple[DoctorCheck, ...]:
        """Diagnostic lines for ``doctor``. Must not raise."""
        ...

    def get_current_track(self) -> TrackInfo:
        """Read the current track. Text is raw: the service sanitizes it."""
        ...

    def execute_action(self, action: NaviBeatAction) -> None:
        """Perform a command action; raises a DomainError on failure."""
        ...
