"""Dispatch bounded taps and always release inputs owned by Commander."""

from abc import ABC, abstractmethod
from collections.abc import Callable

from commander.interfaces import CommanderError
from commander.models import Action, Bounds, Click, Key, Move, Press


class DesktopInput(ABC):
    def __init__(self) -> None:
        self._held_keys: set[Key] = set()
        self._held_buttons: set[int] = set()

    @abstractmethod
    def move(self, x: int, y: int) -> None: ...

    @abstractmethod
    def key(self, key: Key, *, down: bool) -> None: ...

    @abstractmethod
    def button(self, button: int, *, down: bool) -> None: ...

    def perform(
        self,
        action: Action,
        bounds: Bounds,
        pointer_guard: Callable[[], None],
    ) -> None:
        if isinstance(action, Press):
            self._held_keys.add(action.key)
            self.key(action.key, down=True)
            self.release_all()
            return

        self.move(bounds.x + action.x, bounds.y + action.y)
        if isinstance(action, Move):
            return
        if isinstance(action, Click):
            number = {"left": 1, "middle": 2, "right": 3}[action.button]
            self._tap_button(number, pointer_guard)
            return
        for _ in range(abs(action.steps)):
            self._tap_button(4 if action.steps > 0 else 5, pointer_guard)

    def _tap_button(self, button: int, guard: Callable[[], None]) -> None:
        guard()
        self._held_buttons.add(button)
        self.button(button, down=True)
        self.release_all()

    def release_all(self) -> None:
        errors: list[Exception] = []
        for key in tuple(self._held_keys):
            try:
                self.key(key, down=False)
            except Exception as exc:
                errors.append(exc)
            else:
                self._held_keys.remove(key)
        for button in tuple(self._held_buttons):
            try:
                self.button(button, down=False)
            except Exception as exc:
                errors.append(exc)
            else:
                self._held_buttons.remove(button)
        if errors:
            raise CommanderError("Could not release all Commander inputs.") from errors[0]
