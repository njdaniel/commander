import json
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import Mock
from uuid import uuid4

import pytest

from commander.artifacts import LocalArtifacts
from commander.desktop_input import DesktopInput
from commander.games import FortressItaly
from commander.interfaces import PointerGrant, Refused, Screenshot
from commander.models import Bounds, Capabilities, Click, Key, Move, Press, Scroll, SessionConfig
from commander.models import Window as DesktopWindow
from commander.session import GameSession

GAME = DesktopWindow(
    id="0x40",
    title="Combat Mission: Fortress Italy",
    window_class="wine/CM Fortress Italy.exe",
    process_id=42,
    executable=r"C:\Steam\CM Fortress Italy.exe",
    bounds=Bounds(x=100, y=200, width=640, height=400),
)
PNG = b"\x89PNG\r\n\x1a\n"


class MockDesktop(DesktopInput):
    capabilities = Capabilities(
        platform="x11", discovery=True, screenshots=True, mouse=True, keyboard=True
    )

    def __init__(self) -> None:
        super().__init__()
        self.window: DesktopWindow | None = GAME
        self.focused = True
        self.unobscured = True
        self.pointer_over_game = True
        self.events: list[tuple[object, ...]] = []
        self.after_move: Callable[[], None] = lambda: None
        self.on_press: Callable[[], None] = lambda: None

    def list_windows(self) -> list[DesktopWindow]:
        return [self.window] if self.window else []

    def get_window(self, window_id: str) -> DesktopWindow | None:
        return self.window if self.window and self.window.id == window_id else None

    def has_focus(self, window: DesktopWindow) -> bool:
        return self.focused

    def begin_pointer_access(self) -> Callable[[], PointerGrant] | None:
        return None

    def finish_pointer_access(self, grant: PointerGrant) -> None:
        pass

    def refresh_pointer_access(self) -> None:
        pass

    def close_pointer_access(self) -> None:
        pass

    def point_targets(self, window: DesktopWindow, x: int, y: int) -> bool:
        return self.unobscured

    def pointer_targets(self, window: DesktopWindow, x: int, y: int) -> bool:
        return self.pointer_over_game

    def grab(self, window: DesktopWindow) -> Screenshot:
        bounds = window.bounds
        return Screenshot(PNG, bounds.width, bounds.height)

    def move(self, x: int, y: int) -> None:
        self.events.append(("move", x, y))
        self.after_move()

    def key(self, key: Key, *, down: bool) -> None:
        self.events.append(("key", key, down))
        if down:
            self.on_press()

    def button(self, button: int, *, down: bool) -> None:
        self.events.append(("button", button, down))
        if down:
            self.on_press()


@pytest.fixture
def setup(tmp_path: Path) -> tuple[GameSession, MockDesktop, LocalArtifacts]:
    return build_session(tmp_path)


def build_session(tmp_path: Path) -> tuple[GameSession, MockDesktop, LocalArtifacts]:
    desktop = MockDesktop()
    session_id = uuid4()
    artifacts = LocalArtifacts(tmp_path, session_id)
    session = GameSession(
        desktop,
        desktop,
        desktop,
        FortressItaly(),
        artifacts,
        SessionConfig(),
        artifacts.directory / "STOP",
        session_id,
    )
    return session, desktop, artifacts


def test_attach_and_only_use_matching_identity(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
) -> None:
    session, desktop, _ = setup
    with pytest.raises(Refused, match="Attach"):
        session.execute(Press(key="left"))
    desktop.window = GAME.model_copy(update={"executable": "Launcher.exe"})
    with pytest.raises(Refused, match="identity"):
        session.attach(GAME.id)
    desktop.window = GAME
    assert session.attach(GAME.id).focused
    with pytest.raises(Refused, match="Detach"):
        session.attach(GAME.id)
    desktop.window = GAME.model_copy(update={"process_id": 43})
    with pytest.raises(Refused, match="changed"):
        session.execute(Press(key="left"))
    assert session.detach().state == "detached"
    assert desktop.events == []


def test_screenshot_contains_evidence_and_empty_recognition(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
) -> None:
    session, desktop, _ = setup
    session.attach(GAME.id)
    observation, shot = session.screenshot()
    assert Path(observation.artifact).read_bytes() == shot.png
    assert observation.width == 640
    assert observation.recognized == ()
    assert observation.captured_at.utcoffset() is not None
    desktop.focused = False
    with pytest.raises(Refused, match="focus"):
        session.screenshot()


def test_focus_loss_between_pointer_move_and_click(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
) -> None:
    session, desktop, _ = setup
    session.attach(GAME.id)
    desktop.after_move = lambda: setattr(desktop, "focused", False)
    with pytest.raises(Refused, match="focus"):
        session.execute(Click(x=2, y=3))
    assert desktop.events == [("move", 102, 203)]


@pytest.mark.parametrize("obscured", [True, False])
def test_obscured_or_off_window_coordinates(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
    obscured: bool,
) -> None:
    session, desktop, _ = setup
    session.attach(GAME.id)
    desktop.unobscured = not obscured
    with pytest.raises(Refused, match="obscured" if obscured else "inside"):
        session.execute(Move(x=0 if obscured else GAME.bounds.width, y=0))
    assert desktop.events == []


def test_cleanup_and_audit_when_button_press_fails(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
) -> None:
    session, desktop, artifacts = setup
    session.attach(GAME.id)

    def fail() -> None:
        raise OSError("button failed")

    desktop.on_press = fail
    with pytest.raises(OSError, match="button failed"):
        session.execute(Click(x=2, y=3))
    assert desktop.events == [("move", 102, 203), ("button", 1, True), ("button", 1, False)]
    records = [
        json.loads(line)
        for line in (artifacts.directory / "actions.jsonl").read_text().splitlines()
    ]
    assert [entry["result"] for entry in records] == [
        "requested",
        "succeeded",
        "requested",
        "failed",
    ]
    assert records[-1]["request_id"] == records[-2]["request_id"]
    assert records[-1]["timestamp"]


@pytest.mark.parametrize("emergency", [True, False])
def test_local_stop_or_cancellation_between_scroll_steps(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts], emergency: bool
) -> None:
    session, desktop, _ = setup
    status = session.attach(GAME.id)
    cancelled = Event()
    if emergency:
        desktop.on_press = Path(status.emergency_stop_file).touch
    else:
        desktop.on_press = cancelled.set
    with pytest.raises(Refused, match="stopped" if emergency else "cancelled"):
        session.execute(Scroll(x=2, y=3, steps=5), cancelled)
    assert desktop.events == [("move", 102, 203), ("button", 4, True), ("button", 4, False)]
    if emergency:
        Path(status.emergency_stop_file).unlink()
        assert session.status().state == "stopped"


def test_rate_limit_and_stop(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, desktop, _ = setup
    monkeypatch.setattr("commander.session.monotonic", lambda: 10.0)
    session.attach(GAME.id)
    session.execute(Press(key="left"))
    with pytest.raises(Refused, match="rate limit"):
        session.execute(Press(key="right"))
    assert session.stop().state == "stopped"
    with pytest.raises(Refused, match="stopped"):
        session.execute(Press(key="right"))
    assert desktop.events == [("key", "left", True), ("key", "left", False)]


def test_deadline_checked_between_mouse_move_and_click(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, desktop, _ = setup
    now = [10.0]
    monkeypatch.setattr("commander.session.monotonic", lambda: now[0])
    session.attach(GAME.id)
    desktop.after_move = lambda: now.append(now.pop() + 3)
    with pytest.raises(Refused, match="deadline"):
        session.execute(Click(x=0, y=0))
    assert desktop.events == [("move", 100, 200)]


def test_observation_only_window_rejects_input(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
) -> None:
    session, desktop, _ = setup
    desktop.capabilities = Capabilities(
        platform="xwayland",
        discovery=True,
        screenshots=True,
        mouse=False,
        keyboard=False,
        limitation="XWayland input is unverified.",
    )
    session.attach(GAME.id)
    assert session.screenshot()[1].png == PNG
    with pytest.raises(Refused, match="XWayland input"):
        session.execute(Press(key="left"))
    with pytest.raises(Refused, match="XWayland input"):
        session.execute(Click(x=10, y=10))
    assert desktop.events == []


def test_keyboard_only_window_checks_focus_and_rejects_pointer(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
) -> None:
    session, desktop, _ = setup
    desktop.capabilities = Capabilities(
        platform="xwayland",
        discovery=True,
        screenshots=True,
        mouse=False,
        keyboard=True,
        limitation="XWayland pointer input requires compositor-side verification.",
    )
    session.attach(GAME.id)
    with pytest.raises(Refused, match="pointer input"):
        session.execute(Click(x=10, y=10))
    session.execute(Press(key="left"))
    desktop.focused = False
    with pytest.raises(Refused, match="must have focus"):
        session.execute(Press(key="right"))
    assert desktop.events == [("key", "left", True), ("key", "left", False)]


def test_pointer_grant_requires_attachment_and_closes_after_cancellation_or_stop(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, desktop, _ = setup
    cancelled = Event()
    calls: list[str] = []

    grant = Mock()
    grant.close.side_effect = lambda: calls.append("grant-close")

    def open_grant() -> PointerGrant:
        calls.append("grant")
        cancelled.set()
        return grant

    monkeypatch.setattr(desktop, "begin_pointer_access", lambda: open_grant)

    def install(_grant: PointerGrant) -> None:
        calls.append("install")

    monkeypatch.setattr(desktop, "finish_pointer_access", install)
    monkeypatch.setattr(desktop, "close_pointer_access", lambda: calls.append("close"))

    with pytest.raises(Refused, match="Attach a validated game window"):
        session.request_pointer_access(cancelled)
    assert calls == []

    session.attach(GAME.id)
    with pytest.raises(Refused, match="cancelled"):
        session.request_pointer_access(cancelled)
    assert calls == ["grant", "grant-close", "close"]

    status = session.request_pointer_access()
    Path(status.emergency_stop_file).touch()
    assert session.status().state == "stopped"
    assert calls == ["grant", "grant-close", "close", "grant", "install", "close"]


def test_release_failure_stops_session_and_closes_pointer_grant(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, desktop, _ = setup
    closed: list[str] = []
    monkeypatch.setattr(desktop, "close_pointer_access", lambda: closed.append("close"))
    session.attach(GAME.id)

    def fail_release() -> None:
        raise OSError("release failed")

    monkeypatch.setattr(desktop, "release_all", fail_release)
    with pytest.raises(OSError, match="release failed"):
        session.execute(Click(x=2, y=3))
    assert closed == ["close"]
    assert session.status().state == "stopped"


class UnreadableLatch(Path):
    # Fails the same way on every OS, unlike a path under a regular file.
    def stat(self, *, follow_symlinks: bool = True) -> os.stat_result:
        raise PermissionError("stop latch unreadable")


def test_unreadable_stop_latch_closes_pointer_grant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desktop = MockDesktop()
    session_id = uuid4()
    session = GameSession(
        desktop,
        desktop,
        desktop,
        FortressItaly(),
        LocalArtifacts(tmp_path, session_id),
        SessionConfig(),
        UnreadableLatch(tmp_path / "STOP"),
        session_id,
    )
    closed: list[str] = []
    monkeypatch.setattr(desktop, "close_pointer_access", lambda: closed.append("close"))
    with pytest.raises(Refused, match="emergency stop latch"):
        session.status()
    assert closed == ["close"]


def test_pointer_prompt_does_not_block_stop(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, desktop, _ = setup
    prompt_open, answered = Event(), Event()
    grant = Mock()
    finish = Mock()

    def open_grant() -> PointerGrant:
        prompt_open.set()
        assert answered.wait(5)
        return grant

    monkeypatch.setattr(desktop, "begin_pointer_access", lambda: open_grant)
    monkeypatch.setattr(desktop, "finish_pointer_access", finish)
    session.attach(GAME.id)

    with ThreadPoolExecutor(2) as pool:
        request = pool.submit(session.request_pointer_access)
        assert prompt_open.wait(5)
        try:
            # Before the fix this call waited on the session lock until the prompt closed.
            stopped = pool.submit(session.stop).result(timeout=2)
        finally:
            answered.set()
        assert stopped.state == "stopped"
        with pytest.raises(Refused, match="Session stopped"):
            request.result(timeout=5)
    finish.assert_not_called()
    grant.close.assert_called_once()


def test_status_refreshes_pointer_grant(
    setup: tuple[GameSession, MockDesktop, LocalArtifacts],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, desktop, _ = setup
    refreshed: list[str] = []
    monkeypatch.setattr(desktop, "refresh_pointer_access", lambda: refreshed.append("refresh"))
    session.status()
    assert refreshed == ["refresh"]
    session.stop()
    refreshed.clear()
    assert session.status().state == "stopped"
    assert refreshed == []
