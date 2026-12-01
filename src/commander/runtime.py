"""Build one local, dependency-injected desktop session."""

import os
import re
import sys
from collections.abc import Callable, Generator
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from commander.artifacts import LocalArtifacts
from commander.games import DesktopHarness, FortressItaly
from commander.interfaces import (
    CaptureBackend,
    InputBackend,
    PlatformBackend,
    PointerGrant,
    Refused,
    Screenshot,
)
from commander.models import Action, Bounds, Capabilities, SessionConfig, Window
from commander.session import GameSession

DEFAULT_ROOT = Path.home() / ".commander" / "sessions"


class DesktopBackend(PlatformBackend, CaptureBackend, InputBackend, Protocol):
    def close(self) -> None: ...


class UnsupportedDesktop:
    def __init__(self, reason: str) -> None:
        self.capabilities = Capabilities(
            platform="unsupported",
            discovery=False,
            screenshots=False,
            mouse=False,
            keyboard=False,
            limitation=reason,
        )
        self._reason = reason

    def list_windows(self) -> list[Window]:
        raise Refused(self._reason)

    def get_window(self, window_id: str) -> Window | None:
        raise Refused(self._reason)

    def has_focus(self, window: Window) -> bool:
        return False

    def point_targets(self, window: Window, x: int, y: int) -> bool:
        return False

    def pointer_targets(self, window: Window, x: int, y: int) -> bool:
        return False

    def begin_pointer_access(self) -> Callable[[], PointerGrant] | None:
        raise Refused(self._reason)

    def finish_pointer_access(self, grant: PointerGrant) -> None:
        grant.close()
        raise Refused(self._reason)

    def refresh_pointer_access(self) -> None:
        pass

    def close_pointer_access(self) -> None:
        pass

    def grab(self, window: Window) -> Screenshot:
        raise Refused(self._reason)

    def perform(self, action: Action, bounds: Bounds, pointer_guard: object) -> None:
        raise Refused(self._reason)

    def release_all(self) -> None:
        pass

    def close(self) -> None:
        pass


def open_desktop(*, xwayland_keyboard: bool = False) -> DesktopBackend:
    if sys.platform != "linux":
        return UnsupportedDesktop("A native desktop backend is currently available on Linux X11.")
    session_type = os.environ.get("XDG_SESSION_TYPE", "").lower()
    wayland = bool(os.environ.get("WAYLAND_DISPLAY")) or session_type == "wayland"
    if not wayland and session_type != "x11":
        return UnsupportedDesktop("Commander requires an identified Linux desktop session.")
    if not re.fullmatch(r"(?:unix)?:[0-9]+(?:\.[0-9]+)?", os.environ.get("DISPLAY", "")):
        return UnsupportedDesktop("Commander requires a local X11 DISPLAY.")
    from Xlib.error import DisplayConnectionError

    from commander.platform.x11 import X11Desktop

    try:
        # python-xlib can print Xauthority diagnostics during connection setup.
        with redirect_stdout(sys.stderr):
            return X11Desktop(wayland=wayland, xwayland_keyboard=xwayland_keyboard)
    except (DisplayConnectionError, Refused) as exc:
        return UnsupportedDesktop(f"X11 desktop unavailable: {exc}")


@contextmanager
def open_session(
    root: Path,
    config: SessionConfig,
    *,
    test_window: bool,
    xwayland_keyboard: bool = False,
) -> Generator[GameSession]:
    session_id = uuid4()
    artifacts = LocalArtifacts(root.expanduser().resolve(), session_id)
    desktop = open_desktop(xwayland_keyboard=xwayland_keyboard)
    session = GameSession(
        platform=desktop,
        capture=desktop,
        inputs=desktop,
        game=DesktopHarness() if test_window else FortressItaly(),
        artifacts=artifacts,
        config=config,
        stop_file=artifacts.directory / "STOP",
        session_id=session_id,
    )
    try:
        yield session
    finally:
        try:
            session.close()
        finally:
            desktop.close()
