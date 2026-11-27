"""An independent X11 target that shows visual changes after desktop input."""

# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
import os

from Xlib import X, Xatom, display, error

from commander.interfaces import Refused


def run() -> None:
    try:
        connection = display.Display()
    except error.DisplayConnectionError as exc:
        raise Refused(f"Test display unavailable: {exc}") from exc
    screen = connection.screen()
    window = screen.root.create_window(
        80,
        80,
        480,
        300,
        0,
        screen.root_depth,
        background_pixel=screen.white_pixel,
        event_mask=X.ExposureMask | X.ButtonPressMask | X.KeyPressMask | X.StructureNotifyMask,
    )
    window.set_wm_name("Commander Test Window")
    window.set_wm_class("commander-harness", "CommanderHarness")
    window.change_property(connection.intern_atom("_NET_WM_PID"), Xatom.CARDINAL, 32, [os.getpid()])
    delete = connection.intern_atom("WM_DELETE_WINDOW")
    window.set_wm_protocols([delete])
    colors = [
        screen.default_colormap.alloc_named_color(c).pixel
        for c in ("#176B87", "#E7A025", "#9650A0", "#558542")
    ]
    foreground = window.create_gc(foreground=screen.black_pixel)
    count = 0
    window.map()
    connection.flush()
    try:
        while True:
            event = connection.next_event()
            if event.type in {X.ClientMessage, X.DestroyNotify}:
                return
            if event.type in {X.KeyPress, X.ButtonPress}:
                count += 1
            if event.type in {X.Expose, X.KeyPress, X.ButtonPress}:
                window.clear_area()
                foreground.change(foreground=colors[count % len(colors)])
                window.fill_rectangle(foreground, 24, 24, 432, 194)
                foreground.change(foreground=screen.black_pixel)
                window.draw_text(foreground, 24, 252, f"Commander test window - inputs: {count}")
                connection.flush()
    except KeyboardInterrupt:
        pass
    finally:
        connection.close()
