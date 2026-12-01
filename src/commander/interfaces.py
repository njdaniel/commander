"""Contracts implemented by platform drivers, game adapters, and storage."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from commander.models import Action, AuditEntry, Bounds, Capabilities, GameCapabilities, Window


class CommanderError(Exception):
    """An operation was refused or the desktop could not complete it."""


class Refused(CommanderError):
    """A validated request violated a session or platform precondition."""


class PointerGrant(Protocol):
    def close(self) -> None: ...


class PlatformBackend(Protocol):
    @property
    def capabilities(self) -> Capabilities: ...
    def list_windows(self) -> list[Window]: ...
    def get_window(self, window_id: str) -> Window | None: ...
    def has_focus(self, window: Window) -> bool: ...
    def pointer_targets(self, window: Window, x: int, y: int) -> bool: ...
    def point_targets(self, window: Window, x: int, y: int) -> bool: ...
    def begin_pointer_access(self) -> Callable[[], PointerGrant] | None:
        """Validate a pointer request and return a blocking opener, or None if none is needed.

        The session calls the opener without its lock while the operator answers a prompt,
        so the opener must not touch state shared with other platform calls.
        """
        ...

    def finish_pointer_access(self, grant: PointerGrant) -> None:
        """Install an opened grant, or close it and refuse."""
        ...

    def refresh_pointer_access(self) -> None:
        """Close a grant the desktop has revoked so capabilities stay current."""
        ...

    def close_pointer_access(self) -> None: ...


@dataclass(frozen=True)
class Screenshot:
    png: bytes
    width: int
    height: int


class CaptureBackend(Protocol):
    def grab(self, window: Window) -> Screenshot: ...


class InputBackend(Protocol):
    def perform(
        self,
        action: Action,
        bounds: Bounds,
        pointer_guard: Callable[[], None],
    ) -> None: ...
    def release_all(self) -> None: ...


class GameAdapter(Protocol):
    @property
    def capabilities(self) -> GameCapabilities: ...
    def matches(self, window: Window) -> bool: ...


class ArtifactStore(Protocol):
    def save_png(self, png: bytes) -> str: ...
    def append_audit(self, entry: AuditEntry) -> None: ...
