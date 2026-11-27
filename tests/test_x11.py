# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
import asyncio
import base64
import os
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import ImageContent, TextContent

from commander.models import Observation

pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or os.environ.get("COMMANDER_TEST_X11") != "1",
    reason="requires an isolated Xvfb test display",
)


def test_stdio_screenshot_input_focus_and_external_stop(tmp_path: Path) -> None:
    if sys.platform != "linux":
        pytest.skip("requires X11")

    from Xlib import X, Xatom, display
    from Xlib.xobject.drawable import Window as XWindow

    connection = display.Display()
    root: XWindow = connection.screen().root
    if connection.get_selection_owner(connection.intern_atom("WM_S0")) != X.NONE:
        connection.close()
        pytest.fail("Use an isolated display without a window manager for this test.")
    screen = connection.screen()
    harness: XWindow = root.create_window(
        20,
        35,
        300,
        200,
        0,
        screen.root_depth,
        background_pixel=screen.white_pixel,
        event_mask=X.ButtonPressMask | X.ButtonReleaseMask | X.KeyPressMask | X.KeyReleaseMask,
    )
    other: XWindow = root.create_window(
        400, 50, 100, 100, 0, screen.root_depth, background_pixel=screen.black_pixel
    )
    overlay: XWindow = root.create_window(
        100, 100, 30, 30, 0, screen.root_depth, background_pixel=screen.black_pixel
    )
    harness.set_wm_name("Commander Test Window")
    harness.set_wm_class("commander-harness", "CommanderHarness")
    other.set_wm_name("Other")
    other.set_wm_class("other", "Other")
    harness.map()
    other.map()
    clients = connection.intern_atom("_NET_CLIENT_LIST")
    active = connection.intern_atom("_NET_ACTIVE_WINDOW")
    root.change_property(clients, Xatom.WINDOW, 32, [harness.id, other.id])

    def focus(window: XWindow) -> None:
        root.change_property(active, Xatom.WINDOW, 32, [window.id])
        window.set_input_focus(X.RevertToParent, X.CurrentTime)
        connection.sync()

    focus(harness)
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-c",
            "from commander.mcp_server import main; main()",
            "--artifacts",
            str(tmp_path),
            "--test-window",
            "--actions-per-second",
            "30",
        ],
        env={key: value for key, value in os.environ.items()},
    )

    async def verify() -> None:
        async with (
            asyncio.timeout(15),
            stdio_client(params) as (read, write),
            ClientSession(read, write, read_timeout_seconds=timedelta(seconds=4)) as client,
        ):
            await client.initialize()
            listing = await client.call_tool("list_windows", {})
            assert not listing.isError and hex(harness.id) in str(listing.structuredContent)
            attachment = await client.call_tool("attach_game", {"window_id": hex(harness.id)})
            assert not attachment.isError, attachment.content
            frame = await client.call_tool("capture_screenshot", {})
            assert not frame.isError, frame.content
            image, metadata = frame.content
            assert isinstance(image, ImageContent) and isinstance(metadata, TextContent)
            assert base64.b64decode(image.data).startswith(b"\x89PNG\r\n\x1a\n")
            observation = Observation.model_validate_json(metadata.text)
            assert (observation.width, observation.height) == (300, 200)
            assert (observation.window.bounds.x, observation.window.bounds.y) == (20, 35)
            assert Path(observation.artifact).read_bytes() == base64.b64decode(image.data)

            click = await client.call_tool("click", {"x": 24, "y": 25})
            assert not click.isError, click.content
            connection.sync()
            events: list[tuple[int, int, int]] = []
            while connection.pending_events():
                event = connection.next_event()
                events.append((int(event.type), int(event.event_x), int(event.event_y)))
            assert events == [(X.ButtonPress, 24, 25), (X.ButtonRelease, 24, 25)]
            await asyncio.sleep(0.05)

            overlay.map()
            connection.sync()
            blocked = await client.call_tool("click", {"x": 85, "y": 70})
            assert blocked.isError and "obscured" in str(blocked.content)
            overlay.unmap()
            connection.sync()

            key = await client.call_tool("press_key", {"key": "left"})
            assert not key.isError, key.content
            connection.sync()
            input_events: list[int] = []
            while connection.pending_events():
                event = connection.next_event()
                if event.type in {X.KeyPress, X.KeyRelease, X.ButtonPress, X.ButtonRelease}:
                    input_events.append(int(event.type))
            assert input_events == [X.KeyPress, X.KeyRelease]

            # A keyboard focus change must win even while EWMH still names the game.
            other.set_input_focus(X.RevertToParent, X.CurrentTime)
            connection.sync()
            denied = await client.call_tool("press_key", {"key": "left"})
            assert denied.isError and "focus" in str(denied.content)
            focus(harness)

            status = await client.call_tool("get_session_status", {})
            structured = status.structuredContent
            assert structured is not None
            stop = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                "from commander.cli import app; app()",
                "emergency-stop",
                str(structured["session_id"]),
                "--artifacts",
                str(tmp_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await stop.communicate()
            assert stop.returncode == 0, stderr
            assert b"Emergency stop latched" in stdout
            assert Path(str(structured["emergency_stop_file"])).is_file()
            stopped = await client.call_tool("press_key", {"key": "left"})
            assert stopped.isError and "stopped" in str(stopped.content)

    try:
        asyncio.run(verify())
    finally:
        connection.close()
