"""Native X11 window discovery and XTEST desktop input."""

# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
from pathlib import Path

from Xlib import XK, X, Xatom, display, error
from Xlib.ext import xtest
from Xlib.xobject.drawable import Window as XWindow

from commander.desktop_input import DesktopInput
from commander.interfaces import Refused
from commander.models import Bounds, Capabilities, Key, Window


class X11Desktop(DesktopInput):
    capabilities = Capabilities(
        platform="x11", discovery=True, screenshots=True, mouse=True, keyboard=True
    )

    def __init__(self) -> None:
        super().__init__()
        self._display = display.Display()
        if self._display.screen_count() != 1:
            self._display.close()
            raise Refused("Alpha requires a single X11 screen.")
        if "XWAYLAND" in self._display.list_extensions():
            self._display.close()
            raise Refused("XWayland input is disabled.")
        if not self._display.has_extension("XTEST"):
            self._display.close()
            raise Refused("The X11 display does not provide XTEST.")
        self._root: XWindow = self._display.screen().root

    def close(self) -> None:
        self._display.close()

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

    def move(self, x: int, y: int) -> None:
        xtest.fake_input(self._display, X.MotionNotify, root=self._root.id, x=x, y=y)
        self._display.sync()

    def key(self, key: Key, *, down: bool) -> None:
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
