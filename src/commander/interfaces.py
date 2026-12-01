"""Contracts implemented by platform drivers, game adapters, and storage."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from commander.models import Action, AuditEntry, Bounds, Capabilities, GameCapabilities, Window


class CommanderError(Exception):
    """An operation was refused or the desktop could not complete it."""


class Refused(CommanderError):
    """A validated request violated a session or platform precondition."""


class PlatformBackend(Protocol):
    @property
    def capabilities(self) -> Capabilities: ...
    def list_windows(self) -> list[Window]: ...
    def get_window(self, window_id: str) -> Window | None: ...
    def has_focus(self, window: Window) -> bool: ...
    def pointer_targets(self, window: Window, x: int, y: int) -> bool: ...
    def point_targets(self, window: Window, x: int, y: int) -> bool: ...
    def request_pointer_access(self) -> None: ...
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
