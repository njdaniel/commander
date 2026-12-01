"""A pointer-only libei sender for a compositor-granted socket."""

from ctypes import (
    CDLL,
    c_bool,
    c_char_p,
    c_double,
    c_int,
    c_int32,
    c_size_t,
    c_uint32,
    c_uint64,
    c_void_p,
)
from os import close
from select import select
from time import monotonic
from typing import Any, NoReturn

from commander.interfaces import Refused
from commander.models import Bounds

ABSOLUTE, SCROLL, BUTTON = 2, 16, 32
CAPABILITIES = (ABSOLUTE, SCROLL, BUTTON)


class EmulatedPointer:
    def __init__(self, fd: int, layout: tuple[Bounds, ...]) -> None:
        self._context: int | None = None
        self._device: int | None = None
        self._failure: str | None = None
        self._sequence = 0
        self._layout = layout
        try:
            self._lib = CDLL("libei.so.1")
            self._new = self._function("new_sender", c_void_p, c_void_p)
            self._unref = self._function("unref", c_void_p, c_void_p)
            self._configure_name = self._function("configure_name", None, c_void_p, c_char_p)
            self._setup = self._function("setup_backend_fd", c_int, c_void_p, c_int)
            self._get_fd = self._function("get_fd", c_int, c_void_p)
            self._dispatch = self._function("dispatch", None, c_void_p)
            self._get_event = self._function("get_event", c_void_p, c_void_p)
            self._event_unref = self._function("event_unref", c_void_p, c_void_p)
            self._event_type = self._function("event_get_type", c_int, c_void_p)
            self._event_device = self._function("event_get_device", c_void_p, c_void_p)
            self._event_seat = self._function("event_get_seat", c_void_p, c_void_p)
            self._seat_has = self._function("seat_has_capability", c_bool, c_void_p, c_int)
            self._bind = self._function("seat_bind_capabilities", None, c_void_p)
            self._device_has = self._function("device_has_capability", c_bool, c_void_p, c_int)
            self._device_ref = self._function("device_ref", c_void_p, c_void_p)
            self._device_unref = self._function("device_unref", c_void_p, c_void_p)
            self._region = self._function("device_get_region", c_void_p, c_void_p, c_size_t)
            self._region_x = self._function("region_get_x", c_uint32, c_void_p)
            self._region_y = self._function("region_get_y", c_uint32, c_void_p)
            self._region_width = self._function("region_get_width", c_uint32, c_void_p)
            self._region_height = self._function("region_get_height", c_uint32, c_void_p)
            self._region_scale = self._function("region_get_physical_scale", c_double, c_void_p)
            self._start = self._function("device_start_emulating", None, c_void_p, c_uint32)
            self._move = self._function(
                "device_pointer_motion_absolute", None, c_void_p, c_double, c_double
            )
            self._button = self._function("device_button_button", None, c_void_p, c_uint32, c_bool)
            self._scroll = self._function(
                "device_scroll_discrete", None, c_void_p, c_int32, c_int32
            )
            self._now = self._function("now", c_uint64, c_void_p)
            self._frame = self._function("device_frame", None, c_void_p, c_uint64)
            self._context = self._new(None)
            if self._context is None:
                raise Refused("Could not open the compositor's emulated input connection.")
            self._configure_name(self._context, b"Commander pointer")
            result = self._setup(self._context, fd)
            fd = -1  # libei owns the descriptor after this call, including on failure.
            if result != 0:
                raise Refused("Could not connect to the compositor's emulated input service.")
            self._wait_for_device(2.0)
        except BaseException:
            self.close()
            raise
        finally:
            if fd >= 0:
                close(fd)

    def _function(self, name: str, result: Any, *args: Any) -> Any:
        try:
            function = getattr(self._lib, "ei_" + name)
        except AttributeError as exc:
            raise Refused(f"The installed libei.so.1 lacks ei_{name}. Update libei.") from exc
        function.restype = result
        function.argtypes = args
        return function

    def _wait_for_device(self, timeout: float) -> None:
        deadline = monotonic() + timeout
        while self._device is None:
            self._read_events()
            if self._device is not None:
                return
            remaining = deadline - monotonic()
            if remaining <= 0 or not select([self._get_fd(self._context)], [], [], remaining)[0]:
                raise Refused(
                    "No compositor pointer device matched the active, unscaled XWayland outputs."
                )

    @property
    def failed(self) -> bool:
        return self._failure is not None

    def _fail(self, reason: str) -> NoReturn:
        # Latch the failure: libei reports it once, and later sends would be silently dropped.
        self._failure = reason
        raise Refused(reason)

    def _read_events(self) -> None:
        if self._failure is not None:
            raise Refused(self._failure)
        self._dispatch(self._context)
        while event := self._get_event(self._context):
            try:
                kind = self._event_type(event)
                if kind == 2:  # EI_EVENT_DISCONNECT
                    self._fail("The compositor disconnected the pointer session.")
                if kind == 3:  # EI_EVENT_SEAT_ADDED
                    seat = self._event_seat(event)
                    if all(self._seat_has(seat, cap) for cap in CAPABILITIES):
                        self._bind(seat, *(c_int(cap) for cap in CAPABILITIES), c_int(0))
                if kind == 8:  # EI_EVENT_DEVICE_RESUMED
                    self._accept_device(self._event_device(event))
                if kind in (6, 7) and self._event_device(event) == self._device:
                    self._fail("The compositor paused or removed the pointer device.")
            finally:
                self._event_unref(event)

    def _accept_device(self, device: int) -> None:
        if not all(self._device_has(device, cap) for cap in CAPABILITIES):
            return
        unmatched = list(self._layout)
        for index in range(len(self._layout)):
            region = self._region(device, index)
            if not region or self._region_scale(region) != 1.0:
                return
            width, height = self._region_width(region), self._region_height(region)
            if not width or not height:
                return
            output = Bounds(
                x=self._region_x(region), y=self._region_y(region), width=width, height=height
            )
            if output not in unmatched:
                return
            unmatched.remove(output)
        if not self._layout or self._region(device, len(self._layout)):
            return
        if self._device is not None:
            raise Refused("The compositor exposed multiple absolute pointer devices.")
        self._device = self._device_ref(device)
        self._sequence += 1
        self._start(device, self._sequence)

    def move(self, x: int, y: int) -> None:
        if not any(
            output.x <= x < output.x + output.width and output.y <= y < output.y + output.height
            for output in self._layout
        ):
            raise Refused("The pointer position is outside the active XWayland outputs.")
        self._send(self._move, x, y)

    def check_ready(self) -> None:
        self._read_events()

    def button(self, button: int, down: bool) -> None:
        if button in (4, 5):
            if down:
                self._send(self._scroll, 0, -120 if button == 4 else 120)
        else:
            self._send(self._button, {1: 272, 2: 274, 3: 273}[button], down)

    def _send(self, method: Any, *args: Any) -> None:
        self._read_events()
        method(self._device, *args)
        self._frame(self._device, self._now(self._context))
        self._read_events()

    def close(self) -> None:
        if self._device is not None:
            self._device_unref(self._device)
            self._device = None
        if self._context is not None:
            self._unref(self._context)
            self._context = None
