"""X11 desktop interaction and consent-based XWayland pointer input."""

# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
import os
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from time import monotonic, sleep

from jeepney.wrappers import DBusErrorResponse
from mss.screenshot import ScreenShot
from mss.tools import to_png
from Xlib import XK, X, Xatom, display, error
from Xlib.ext import xtest
from Xlib.xobject.drawable import Window as XWindow

from commander.capture import DesktopCapture
from commander.desktop_input import DesktopInput
from commander.interfaces import PointerGrant, Refused, Screenshot
from commander.models import Action, Bounds, Capabilities, Key, Move, Window
from commander.platform.emulated_pointer import EmulatedPointer
from commander.platform.wayland_pointer import WaylandPointer


class X11Desktop(DesktopInput):
    def __init__(self, *, wayland: bool = False, xwayland_keyboard: bool = False) -> None:
        super().__init__()
        self._display = display.Display()
        try:
            if self._display.screen_count() != 1:
                raise Refused("Alpha requires a single X11 screen.")
            xwayland = "XWAYLAND" in self._display.list_extensions()
            if xwayland != wayland:
                raise Refused("The X server does not match the Linux desktop session type.")
            has_xtest = self._display.has_extension("XTEST")
            if not xwayland and not has_xtest:
                raise Refused("The X11 display does not provide XTEST.")
        except Exception:
            self._display.close()
            raise
        limitation = None
        if xwayland:
            limitation = (
                "XWayland pointer input requires approval through the Remote Desktop portal."
            )
            if not xwayland_keyboard:
                limitation += " Keyboard input is opt-in with --xwayland-keyboard."
            elif not has_xtest:
                limitation += " Keyboard input requires XTEST."
        self.capabilities = Capabilities(
            platform="xwayland" if xwayland else "x11",
            discovery=True,
            screenshots=True,
            mouse=not xwayland,
            keyboard=has_xtest and (not xwayland or xwayland_keyboard),
            limitation=limitation,
        )
        self._root: XWindow = self._display.screen().root
        self._desktop_capture = DesktopCapture()
        self._pointer: WaylandPointer | None = None
        self._randr_monitors: bool | None = None
        self._initial_capabilities = self.capabilities

    def close(self) -> None:
        try:
            self.close_pointer_access()
        finally:
            self._display.close()

    def begin_pointer_access(self) -> Callable[[], PointerGrant] | None:
        if self.capabilities.platform == "x11":
            return None
        if self._pointer is not None:
            self._portal_pointer()
            return None
        if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
            raise Refused(
                "DBUS_SESSION_BUS_ADDRESS is unset. Start Commander from the desktop session "
                "or preserve that variable in the MCP client configuration."
            )
        try:
            layout = self._display_layout()
        except error.XError as exc:
            raise Refused(f"Could not read the XWayland display layout: {exc}") from exc

        def open_grant() -> PointerGrant:
            # Uses only its own D-Bus and libei connections, never the shared X display.
            try:
                return WaylandPointer(layout)
            except (DBusErrorResponse, OSError) as exc:
                raise Refused(f"Could not open the desktop pointer portal: {exc}") from exc

        return open_grant

    def finish_pointer_access(self, grant: PointerGrant) -> None:
        if self._pointer is not None or not isinstance(grant, WaylandPointer):
            grant.close()
            raise Refused("A desktop pointer grant is already active.")
        self._pointer = grant
        self._portal_pointer()
        keyboard_limitation = (
            None if self.capabilities.keyboard else "XWayland keyboard input is unavailable."
        )
        self.capabilities = self._initial_capabilities.model_copy(
            update={"mouse": True, "limitation": keyboard_limitation}
        )

    def _display_layout(self) -> tuple[Bounds, ...]:
        get_monitors = getattr(self._root, "xrandr_get_monitors", None)
        if get_monitors is None or not self._has_randr_monitors():
            # Keep the single-output path on XWayland servers without RandR 1.5.
            geometry = self._root.get_geometry()
            return (Bounds(x=0, y=0, width=geometry.width, height=geometry.height),)
        outputs = [
            Bounds(
                x=monitor.x,
                y=monitor.y,
                width=monitor.width_in_pixels,
                height=monitor.height_in_pixels,
            )
            for monitor in get_monitors(is_active=True).monitors
        ]
        if not outputs:
            raise Refused("XWayland did not report any active outputs.")
        return tuple(
            sorted(outputs, key=lambda output: (output.x, output.y, output.width, output.height))
        )

    def refresh_pointer_access(self) -> None:
        if self._pointer is None:
            return
        # A revoked grant fails this check, which closes it and resets the capabilities.
        with suppress(Refused):
            self._portal_pointer()

    def _has_randr_monitors(self) -> bool:
        if self._randr_monitors is None:
            supported = False
            if self._display.has_extension("RANDR"):
                version = self._display.xrandr_query_version()
                supported = (version.major_version, version.minor_version) >= (1, 5)
            self._randr_monitors = supported
        return self._randr_monitors

    def close_pointer_access(self) -> None:
        if self._pointer is None:
            return
        try:
            self._pointer.close()
        finally:
            self._pointer = None
            self.capabilities = self._initial_capabilities

    def _portal_pointer(self) -> EmulatedPointer:
        if self._pointer is None:
            raise Refused("Request desktop pointer access first.")
        try:
            if self._display_layout() != self._pointer.layout:
                raise Refused("The XWayland display layout changed.")
            return self._pointer.check_open()
        except (Refused, DBusErrorResponse, OSError, error.XError) as exc:
            self.close_pointer_access()
            raise Refused(f"The desktop pointer session is no longer available: {exc}") from exc

    def _send_pointer(self, send: Callable[[EmulatedPointer], None]) -> None:
        pointer = self._portal_pointer()
        try:
            send(pointer)
        except Refused:
            # A lost device would drop later input silently, so end the grant.
            if pointer.failed:
                self.close_pointer_access()
            raise

    def _release_pointer_button(self, button: int) -> None:
        # Skip the portal and layout checks that guard new input. If the release cannot be
        # sent, closing the emulated device releases its pressed buttons instead.
        pointer = self._pointer
        if pointer is None:
            return
        try:
            pointer.release_button(button)
        except Refused:
            self.close_pointer_access()

    def perform(self, action: Action, bounds: Bounds, pointer_guard: Callable[[], None]) -> None:
        super().perform(action, bounds, pointer_guard)
        if self.capabilities.platform == "xwayland" and isinstance(action, Move):
            pointer_guard()

    def _property(self, window: XWindow, name: str, kind: int):
        return window.get_full_property(self._display.intern_atom(name), kind)

    def _clients(self) -> list[int]:
        value = self._property(self._root, "_NET_CLIENT_LIST", Xatom.WINDOW)
        if value is None:
            return []
        return [int(item) for item in value.value]

    def list_windows(self) -> list[Window]:
        return [window for xid in self._clients() if (window := self._window(xid)) is not None]

    def get_window(self, window_id: str) -> Window | None:
        try:
            xid = int(window_id, 16)
        except ValueError:
            return None
        return self._window(xid) if xid in self._clients() else None

    def _resource(self, xid: int) -> XWindow:
        return self._display.create_resource_object("window", xid)

    def _window(self, xid: int) -> Window | None:
        resource = self._resource(xid)
        try:
            attrs = resource.get_attributes()
            if attrs.map_state != X.IsViewable:
                return None
            title_property = self._property(
                resource, "_NET_WM_NAME", self._display.intern_atom("UTF8_STRING")
            )
            if title_property is not None and isinstance(title_property.value, bytes):
                title = title_property.value.decode("utf-8", errors="replace")
            else:
                title = resource.get_wm_name()
            wm_class = resource.get_wm_class()
            if not isinstance(title, str) or not title or not wm_class:
                return None
            pid_property = self._property(resource, "_NET_WM_PID", Xatom.CARDINAL)
            pid = (
                int(pid_property.value[0])
                if pid_property is not None and pid_property.value
                else None
            )
            geometry = resource.get_geometry()
            origin = self._root.translate_coords(resource.id, 0, 0)
            return Window(
                id=hex(xid),
                title=title,
                window_class="/".join(wm_class),
                process_id=pid,
                executable=process_image(pid),
                bounds=Bounds(x=origin.x, y=origin.y, width=geometry.width, height=geometry.height),
            )
        except error.BadWindow:
            return None

    def _within(self, resource: object, target: int) -> bool:
        try:
            while isinstance(resource, XWindow) and resource.id != self._root.id:
                if resource.id == target:
                    return True
                resource = resource.query_tree().parent
        except error.BadWindow:
            return False
        return False

    def has_focus(self, window: Window) -> bool:
        active = self._property(self._root, "_NET_ACTIVE_WINDOW", Xatom.WINDOW)
        return (
            active is not None
            and bool(len(active.value))
            and int(active.value[0]) == int(window.id, 16)
            and self._within(self._display.get_input_focus().focus, int(window.id, 16))
        )

    def pointer_targets(self, window: Window, x: int, y: int) -> bool:
        pointer = self._root.query_pointer()
        if self.capabilities.platform == "xwayland":
            # When native Wayland owns the pointer, XWayland can retain the old coordinates.
            translated = self._root.translate_coords(self._root.id, x, y)
            if not isinstance(pointer.child, XWindow) or pointer.child != translated.child:
                return False
        return (
            pointer.same_screen
            and (pointer.root_x, pointer.root_y) == (x, y)
            and self.point_targets(window, x, y)
        )

    def point_targets(self, window: Window, x: int, y: int) -> bool:
        target = int(window.id, 16)
        if not (-32768 <= x <= 32767 and -32768 <= y <= 32767):
            return False
        try:
            current: XWindow = self._root
            while True:
                point = current.translate_coords(self._root.id, x, y)
                child = point.child
                if not isinstance(child, XWindow):
                    return False
                if child.id == target:
                    return True
                current = child
        except error.BadWindow:
            return False

    def grab(self, window: Window) -> Screenshot:
        if self.capabilities.platform == "x11":
            return self._desktop_capture.grab(window)
        return self._grab_drawable(window)

    def _grab_drawable(self, window: Window) -> Screenshot:
        bounds = window.bounds
        width, height = bounds.width, bounds.height
        try:
            frame = self._resource(int(window.id, 16)).get_image(
                0, 0, width, height, X.ZPixmap, 0xFFFFFFFF
            )
        except (error.BadDrawable, error.BadMatch, error.BadWindow) as exc:
            raise Refused("XWayland could not read the attached window pixels.") from exc

        info = self._display.display.info
        screen = self._display.screen()
        has_bgrx_visual = any(
            visual.visual_id == frame.visual
            and (visual.red_mask, visual.green_mask, visual.blue_mask) == (0xFF0000, 0xFF00, 0xFF)
            for depth in screen.allowed_depths
            if depth.depth == frame.depth
            for visual in depth.visuals
        )
        packed_32 = any(
            fmt.depth == frame.depth and fmt.bits_per_pixel == 32 for fmt in info.pixmap_formats
        )
        if (
            info.image_byte_order != X.LSBFirst
            or not has_bgrx_visual
            or not packed_32
            or len(frame.data) != width * height * 4
        ):
            raise Refused("XWayland returned an unsupported window pixel format.")

        pixels = ScreenShot(
            bytearray(frame.data), {"left": 0, "top": 0, "width": width, "height": height}
        )
        png = to_png(pixels.rgb, pixels.size)
        if png is None:
            raise Refused("PNG encoding failed.")
        return Screenshot(png, width, height)

    def move(self, x: int, y: int) -> None:
        if self.capabilities.platform == "xwayland":
            self._send_pointer(lambda pointer: pointer.move(x, y))
            deadline = monotonic() + 0.2
            while monotonic() < deadline:
                pointer = self._root.query_pointer()
                if (pointer.root_x, pointer.root_y) == (x, y) and isinstance(
                    pointer.child, XWindow
                ):
                    return
                sleep(0.005)
            raise Refused("XWayland could not verify the requested pointer position.")
        xtest.fake_input(self._display, X.MotionNotify, root=self._root.id, x=x, y=y)
        self._display.sync()

    def key(self, key: Key, *, down: bool) -> None:
        if not self.capabilities.keyboard:
            raise Refused("Keyboard input is unavailable on this display.")
        names = {
            "up": "Up",
            "down": "Down",
            "left": "Left",
            "right": "Right",
            "enter": "Return",
            "escape": "Escape",
            "tab": "Tab",
            "page_up": "Page_Up",
            "page_down": "Page_Down",
            "home": "Home",
            "end": "End",
            "plus": "KP_Add",
            "minus": "minus",
        }
        code = self._display.keysym_to_keycode(XK.string_to_keysym(names.get(key, key)))
        if not code:
            raise Refused("The key is unavailable in the active X11 keyboard layout.")
        xtest.fake_input(self._display, X.KeyPress if down else X.KeyRelease, code)
        self._display.sync()

    def button(self, button: int, *, down: bool) -> None:
        if self.capabilities.platform == "xwayland":
            if down:
                self._send_pointer(lambda pointer: pointer.button(button, True))
            elif self._pointer is not None:
                self._release_pointer_button(button)
            return
        xtest.fake_input(self._display, X.ButtonPress if down else X.ButtonRelease, button)
        self._display.sync()


def process_image(pid: int | None) -> str | None:
    if not pid or pid < 0:
        return None
    proc = Path("/proc") / str(pid)
    try:
        with (proc / "cmdline").open("rb") as cmdline:
            first_argument = cmdline.read(4096).split(b"\x00", 1)[0]
        argv0 = first_argument.decode(errors="replace")
        return argv0 if argv0.casefold().endswith(".exe") else str((proc / "exe").readlink())
    except OSError:
        return None
