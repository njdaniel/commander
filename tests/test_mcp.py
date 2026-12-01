import asyncio
import base64
from pathlib import Path

from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import ImageContent, TextContent
from test_session import GAME, PNG, build_session

from commander.mcp_server import create_server
from commander.models import Observation


def test_mcp_tool_contracts(tmp_path: Path) -> None:
    session, desktop, _ = build_session(tmp_path)

    async def verify() -> None:
        async with create_connected_server_and_client_session(create_server(session)) as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            assert tools.keys() == {
                "list_windows",
                "get_session_status",
                "attach_game",
                "detach_game",
                "request_pointer_access",
                "capture_screenshot",
                "get_game_capabilities",
                "click",
                "move_mouse",
                "press_key",
                "scroll",
                "release_all_inputs",
                "stop_session",
            }
            discovery = await client.call_tool("list_windows", {})
            assert not discovery.isError
            assert GAME.id in str(discovery.structuredContent)
            denied = await client.call_tool("press_key", {"key": "left"})
            assert denied.isError
            attached = await client.call_tool("attach_game", {"window_id": GAME.id})
            assert not attached.isError
            bad_input = await client.call_tool("click", {"x": -1, "y": 0})
            assert bad_input.isError
            screenshot = await client.call_tool("capture_screenshot", {})
            assert not screenshot.isError
            assert screenshot.structuredContent is None
            image, metadata = screenshot.content
            assert isinstance(image, ImageContent) and image.mimeType == "image/png"
            assert base64.b64decode(image.data) == PNG
            assert isinstance(metadata, TextContent)
            evidence = Observation.model_validate_json(metadata.text)
            assert evidence.window.id == GAME.id
            result = await client.call_tool("click", {"x": 2, "y": 3})
            assert not result.isError
            assert desktop.events == [("move", 102, 203), ("button", 1, True), ("button", 1, False)]
            stopped = await client.call_tool("stop_session", {})
            assert not stopped.isError
            assert (await client.call_tool("move_mouse", {"x": 2, "y": 3})).isError

    asyncio.run(verify())
