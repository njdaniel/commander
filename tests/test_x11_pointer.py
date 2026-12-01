import sys
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from commander.interfaces import Refused
from commander.models import Capabilities

if TYPE_CHECKING:
    from commander.platform.x11 import X11Desktop

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="X11 backend is Linux-only")


def desktop_with_grant(monkeypatch: pytest.MonkeyPatch, pointer: Mock) -> "tuple[X11Desktop, Mock]":
    from commander.platform.x11 import X11Desktop

    # Skip __init__: these tests cover grant bookkeeping, not the X display.
    desktop = X11Desktop.__new__(X11Desktop)
    initial = Capabilities(
        platform="xwayland", discovery=True, screenshots=True, mouse=False, keyboard=False
    )
    grant = Mock()
    desktop._initial_capabilities = initial  # pyright: ignore[reportPrivateUsage]
    desktop.capabilities = initial.model_copy(update={"mouse": True})
    desktop._pointer = grant  # pyright: ignore[reportPrivateUsage]
    monkeypatch.setattr(desktop, "_portal_pointer", lambda: pointer)
    return desktop, grant


def test_lost_pointer_device_closes_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    pointer = Mock(failed=True)
    pointer.move.side_effect = Refused("The compositor paused or removed the pointer device.")
    desktop, grant = desktop_with_grant(monkeypatch, pointer)

    with pytest.raises(Refused, match="paused or removed"):
        desktop.move(10, 10)
    grant.close.assert_called_once()
    assert desktop._pointer is None  # pyright: ignore[reportPrivateUsage]
    assert desktop.capabilities.mouse is False


def test_refused_point_keeps_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    pointer = Mock(failed=False)
    pointer.move.side_effect = Refused("The pointer position is outside the active outputs.")
    desktop, grant = desktop_with_grant(monkeypatch, pointer)

    with pytest.raises(Refused, match="outside"):
        desktop.move(99999, 10)
    grant.close.assert_not_called()
    assert desktop.capabilities.mouse is True
