"""Serialize attachment, observation and input through one fail-closed session."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from threading import Event, RLock
from time import monotonic
from uuid import UUID, uuid4

from commander.interfaces import (
    ArtifactStore,
    CaptureBackend,
    GameAdapter,
    InputBackend,
    PlatformBackend,
    Refused,
    Screenshot,
)
from commander.models import (
    Action,
    AuditEntry,
    AuditResult,
    Click,
    Move,
    Observation,
    Scroll,
    SessionConfig,
    SessionStatus,
    Window,
)


class GameSession:
    def __init__(
        self,
        platform: PlatformBackend,
        capture: CaptureBackend,
        inputs: InputBackend,
        game: GameAdapter,
        artifacts: ArtifactStore,
        config: SessionConfig,
        stop_file: Path,
        session_id: UUID,
    ) -> None:
        self.platform = platform
        self.game = game
        self._capture = capture
        self._inputs = inputs
        self._artifacts = artifacts
        self._config = config
        self._stop_file = stop_file
        self._id = str(session_id)
        self._window: Window | None = None
        self._lock = RLock()
        self._stopped = Event()
        self._next_input = 0.0

    def _is_stopped(self) -> bool:
        if not self._stopped.is_set():
            try:
                self._stop_file.stat()
            except FileNotFoundError:
                pass
            except OSError as exc:
                self._latch_stop()
                raise Refused("Could not verify the emergency stop latch.") from exc
            else:
                self._stopped.set()
                self._close_pointer_access()
        return self._stopped.is_set()

    def _require_running(self) -> None:
        if self._is_stopped():
            raise Refused("Session stopped. Start a new session to resume.")

    def list_windows(self) -> list[Window]:
        with self._lock:
            return self.platform.list_windows()

    def status(self) -> SessionStatus:
        with self._lock:
            stopped = self._is_stopped()
            if not stopped:
                self.platform.refresh_pointer_access()
            state = "stopped" if stopped else "attached" if self._window else "detached"
            return SessionStatus(
                session_id=self._id,
                state=state,
                window=self._window,
                focused=self._has_attached_focus() if not stopped else False,
                platform=self.platform.capabilities,
                game=self.game.capabilities,
                emergency_stop_file=str(self._stop_file),
            )

    def _audit[T](
        self,
        operation: str,
        details: dict[str, object],
        window_id: str | None,
        run: Callable[[], T],
    ) -> T:
        request_id = str(uuid4())

        def write(result: AuditResult, error: str | None) -> None:
            self._artifacts.append_audit(
                AuditEntry(
                    request_id=request_id,
                    session_id=self._id,
                    timestamp=datetime.now(UTC),
                    operation=operation,
                    window_id=window_id,
                    details=details,
                    result=result,
                    error=error,
                )
            )

        write("requested", None)
        try:
            value = run()
        except BaseException as exc:
            write(
                "refused" if isinstance(exc, Refused) else "failed", str(exc) or type(exc).__name__
            )
            raise
        write("succeeded", None)
        return value

    def attach(self, window_id: str) -> SessionStatus:
        def run() -> SessionStatus:
            self._require_running()
            if self._window is not None:
                raise Refused("Detach the current window before attaching another.")
            window = self.platform.get_window(window_id)
            if window is None or not self.game.matches(window):
                raise Refused("The window does not match the selected game's identity.")
            self._window = window
            return self.status()

        with self._lock:
            return self._audit("attach_game", {}, window_id, run)

    def detach(self) -> SessionStatus:
        def run() -> SessionStatus:
            self._window = None
            self._close_pointer_access()
            return self.status()

        with self._lock:
            return self._audit("detach_game", {}, self._window_id(), run)

    def _window_id(self) -> str | None:
        return self._window.id if self._window else None

    def _has_attached_focus(self) -> bool:
        if self._window is None:
            return False
        current = self.platform.get_window(self._window.id)
        return (
            current is not None
            and current.identity() == self._window.identity()
            and self.platform.has_focus(current)
        )

    def _current_window(self) -> Window:
        self._require_running()
        if self._window is None:
            raise Refused("Attach a validated game window first.")
        window = self.platform.get_window(self._window.id)
        if window is None or window.identity() != self._window.identity():
            raise Refused("The attached window changed or closed. Detach and reattach.")
        return window

    def _focused_window(self) -> Window:
        window = self._current_window()
        if not self.platform.has_focus(window):
            raise Refused("The attached game window must have focus.")
        return window

    def request_pointer_access(self, cancelled: Event | None = None) -> SessionStatus:
        def check_cancelled() -> None:
            if cancelled is not None and cancelled.is_set():
                raise Refused("Pointer access request cancelled.")

        def run() -> SessionStatus:
            with self._lock:
                check_cancelled()
                window = self._current_window()
                open_grant = self.platform.begin_pointer_access()
            # Wait for the operator's answer without the session lock so that status, stop,
            # detach, and release calls stay responsive while the prompt is open.
            grant = open_grant() if open_grant is not None else None
            with self._lock:
                try:
                    check_cancelled()
                    if self._current_window().identity() != window.identity():
                        raise Refused("The attached window changed during the pointer request.")
                    if grant is not None:
                        pending, grant = grant, None
                        self.platform.finish_pointer_access(pending)
                    return self.status()
                except BaseException:
                    if grant is not None:
                        grant.close()
                    self.platform.close_pointer_access()
                    raise

        with self._lock:
            window_id = self._window_id()
        return self._audit("request_pointer_access", {}, window_id, run)

    def screenshot(self) -> tuple[Observation, Screenshot]:
        def run() -> tuple[Observation, Screenshot]:
            window = self._focused_window()
            captured_at = datetime.now(UTC)
            shot = self._capture.grab(window)
            if self._focused_window() != window:
                raise Refused("The window changed during capture.")
            return Observation(
                captured_at=captured_at,
                window=window,
                artifact=self._artifacts.save_png(shot.png),
                width=shot.width,
                height=shot.height,
            ), shot

        with self._lock:
            return self._audit("capture_screenshot", {}, self._window_id(), run)

    def execute(self, action: Action, cancelled: Event | None = None) -> None:
        deadline = monotonic() + self._config.action_timeout_seconds

        def check_live() -> None:
            if cancelled is not None and cancelled.is_set():
                raise Refused("Action cancelled.")
            if monotonic() >= deadline:
                raise Refused("Action deadline elapsed.")
            self._require_running()

        def run() -> None:
            check_live()
            capabilities = self.platform.capabilities
            supported = capabilities.keyboard if action.kind == "press_key" else capabilities.mouse
            if not supported:
                raise Refused(capabilities.limitation or "Desktop input is unavailable.")
            window = self._focused_window()
            point: tuple[int, int] | None = None
            if isinstance(action, Move | Click | Scroll):
                if action.x >= window.bounds.width or action.y >= window.bounds.height:
                    raise Refused("Coordinates must be inside the attached window.")
                point = window.bounds.x + action.x, window.bounds.y + action.y
                if not self.platform.point_targets(window, *point):
                    raise Refused("The coordinates are obscured or outside the game window.")
            if isinstance(action, Scroll) and action.steps == 0:
                raise Refused("Scroll steps must be nonzero.")

            def validate_target() -> None:
                check_live()
                if self._focused_window() != window:
                    raise Refused("The window moved or resized during the action.")

            def pointer_guard() -> None:
                validate_target()
                if point is None or not self.platform.pointer_targets(window, *point):
                    raise Refused("The pointer is no longer at the requested game position.")
                check_live()

            validate_target()
            check_live()
            now = monotonic()
            if now < self._next_input:
                raise Refused("Action rate limit exceeded. Wait and retry deliberately.")
            self._next_input = now + 1 / self._config.actions_per_second
            try:
                self._inputs.perform(action, window.bounds, pointer_guard)
            finally:
                self._release_owned()

        with self._lock:
            self._audit(action.kind, action.model_dump(mode="json"), self._window_id(), run)

    def _latch_stop(self) -> None:
        # Every path into the stopped state must also end the desktop pointer grant.
        self._stopped.set()
        self.platform.close_pointer_access()

    def _release_owned(self) -> None:
        try:
            self._inputs.release_all()
        except Exception:
            self._latch_stop()
            raise

    def _close_pointer_access(self) -> None:
        try:
            self._release_owned()
        finally:
            self.platform.close_pointer_access()

    def release_inputs(self) -> None:
        with self._lock:
            self._audit("release_all_inputs", {}, self._window_id(), self._release_owned)

    def stop(self) -> SessionStatus:
        self._stopped.set()

        def run() -> SessionStatus:
            self._close_pointer_access()
            return self.status()

        with self._lock:
            return self._audit("stop_session", {}, self._window_id(), run)

    def close(self) -> None:
        self._stopped.set()
        with self._lock:
            self._close_pointer_access()
