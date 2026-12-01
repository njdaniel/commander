"""Validated records shared by the desktop, session, and client boundaries."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

type AuditResult = Literal["requested", "succeeded", "refused", "failed"]
type PlatformName = Literal["x11", "xwayland", "windows", "unsupported"]
type Key = Literal[
    "a",
    "b",
    "c",
    "d",
    "e",
    "f",
    "g",
    "h",
    "i",
    "j",
    "k",
    "l",
    "m",
    "n",
    "o",
    "p",
    "q",
    "r",
    "s",
    "t",
    "u",
    "v",
    "w",
    "x",
    "y",
    "z",
    "0",
    "1",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "9",
    "up",
    "down",
    "left",
    "right",
    "enter",
    "escape",
    "space",
    "tab",
    "page_up",
    "page_down",
    "home",
    "end",
    "plus",
    "minus",
]
type Button = Literal["left", "middle", "right"]
type Offset = Annotated[int, Field(strict=True, ge=0)]
type ScrollSteps = Annotated[int, Field(strict=True, ge=-5, le=5)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Bounds(Record):
    x: int
    y: int
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]


class Window(Record):
    id: str
    title: str
    window_class: str
    process_id: int | None = None
    executable: str | None = None
    bounds: Bounds

    def identity(self) -> tuple[str, str, int | None, str | None, str]:
        return self.id, self.window_class, self.process_id, self.executable, self.title


class Capabilities(Record):
    platform: PlatformName
    discovery: bool
    screenshots: bool
    mouse: bool
    keyboard: bool
    limitation: str | None = None


class GameCapabilities(Record):
    game_id: str
    name: str
    semantic_commands: tuple[str, ...] = ()
    recognized_state: tuple[str, ...] = ()


class SessionConfig(Record):
    actions_per_second: float = Field(default=5, gt=0, le=30)
    action_timeout_seconds: float = Field(default=2, gt=0, le=10)


class SessionStatus(Record):
    session_id: str
    state: Literal["detached", "attached", "stopped"]
    window: Window | None
    focused: bool
    platform: Capabilities
    game: GameCapabilities
    emergency_stop_file: str


class Recognition(Record):
    field: str
    value: str | int | float | bool | None
    confidence: float = Field(ge=0, le=1)
    evidence: str


class Observation(Record):
    captured_at: datetime
    window: Window
    artifact: str
    width: int
    height: int
    recognized: tuple[Recognition, ...] = ()


class Move(Record):
    kind: Literal["move_mouse"] = "move_mouse"
    x: Offset
    y: Offset


class Click(Record):
    kind: Literal["click"] = "click"
    x: Offset
    y: Offset
    button: Button = "left"


class Press(Record):
    kind: Literal["press_key"] = "press_key"
    key: Key


class Scroll(Record):
    kind: Literal["scroll"] = "scroll"
    x: Offset
    y: Offset
    steps: ScrollSteps


type Action = Annotated[Move | Click | Press | Scroll, Field(discriminator="kind")]


class AuditEntry(Record):
    request_id: str
    session_id: str
    timestamp: datetime
    operation: str
    window_id: str | None
    details: dict[str, object] = Field(default_factory=dict)
    result: AuditResult
    error: str | None = None
