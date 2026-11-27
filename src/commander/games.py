"""Game and independently controlled desktop test-window identity policies."""

import re
from pathlib import PureWindowsPath

from commander.models import GameCapabilities, Window


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


class FortressItaly:
    capabilities = GameCapabilities(
        game_id="combat_mission_fortress_italy",
        name="Combat Mission: Fortress Italy",
    )

    def matches(self, window: Window) -> bool:
        if window.executable is None:
            return False
        image = PureWindowsPath(window.executable).name.casefold()
        title = normalize(window.title)
        return image == "cm fortress italy.exe" and (
            "fortress italy" in title or title in {"combat mission", "cmfi"}
        )


class DesktopHarness:
    capabilities = GameCapabilities(game_id="desktop_harness", name="Commander Test Window")

    def matches(self, window: Window) -> bool:
        return (
            window.title == "Commander Test Window"
            and window.window_class.split("/")[-1] == "CommanderHarness"
        )
