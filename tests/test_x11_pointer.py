# pyright: reportPrivateUsage=false
import sys
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from commander.interfaces import Refused
from commander.models import Bounds, Capabilities

if TYPE_CHECKING:
    from commander.platform.x11 import X11Desktop

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="X11 backend is Linux-only")

MAIN = Bounds(x=0, y=0, width=3440, height=1440)
SECONDARY = Bounds(x=3440, y=0, width=1920, height=1200)


def make_desktop(grant: Mock | None = None) -> "X11Desktop":
    from commander.platform.x11 import X11Desktop

    # Skip __init__: these tests cover grant bookkeeping, not a live X display.
    desktop = X11Desktop.__new__(X11Desktop)
    initial = Capabilities(
        platform="xwayland", discovery=True, screenshots=True, mouse=False, keyboard=False
    )
    desktop._initial_capabilities = initial
    desktop.capabilities = initial.model_copy(update={"mouse": grant is not None})
    desktop._pointer = grant  # type: ignore[assignment]
    desktop._randr_monitors = None
    desktop._display = Mock()
    desktop._root = Mock()
    return desktop


def test_lost_pointer_device_closes_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    grant = Mock()
    desktop = make_desktop(grant)
    pointer = Mock(failed=True)
    pointer.move.side_effect = Refused("The compositor paused or removed the pointer device.")
    monkeypatch.setattr(desktop, "_portal_pointer", lambda: pointer)

    with pytest.raises(Refused, match="paused or removed"):
        desktop.move(10, 10)
    grant.close.assert_called_once()
    assert desktop._pointer is None
    assert desktop.capabilities.mouse is False


def test_refused_point_keeps_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    grant = Mock()
    desktop = make_desktop(grant)
    pointer = Mock(failed=False)
    pointer.move.side_effect = Refused("The pointer position is outside the active outputs.")
    monkeypatch.setattr(desktop, "_portal_pointer", lambda: pointer)

    with pytest.raises(Refused, match="outside"):
        desktop.move(99999, 10)
    grant.close.assert_not_called()
    assert desktop.capabilities.mouse is True


def test_missing_session_bus_is_a_clear_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DBUS_SESSION_BUS_ADDRESS", raising=False)
    with pytest.raises(Refused, match="DBUS_SESSION_BUS_ADDRESS is unset"):
        make_desktop().begin_pointer_access()


def test_layout_x_error_is_a_clear_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    from Xlib import error

    class FakeXError(error.XError):
        def __init__(self) -> None:
            Exception.__init__(self)

        def __str__(self) -> str:
            return "BadRequest"

    def fail() -> tuple[Bounds, ...]:
        raise FakeXError()

    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent")
    desktop = make_desktop()
    monkeypatch.setattr(desktop, "_display_layout", fail)
    with pytest.raises(Refused, match="Could not read the XWayland display layout: BadRequest"):
        desktop.begin_pointer_access()


@pytest.mark.parametrize(
    "version, expected",
    [((1, 4), (MAIN,)), ((1, 5), (MAIN, SECONDARY))],
)
def test_layout_needs_randr_1_5_for_monitors(
    version: tuple[int, int], expected: tuple[Bounds, ...]
) -> None:
    display, root = Mock(), Mock()
    display.has_extension.return_value = True
    display.xrandr_query_version.return_value = Mock(
        major_version=version[0], minor_version=version[1]
    )
    root.get_geometry.return_value = Mock(width=MAIN.width, height=MAIN.height)
    root.xrandr_get_monitors.return_value = Mock(
        monitors=[
            Mock(x=b.x, y=b.y, width_in_pixels=b.width, height_in_pixels=b.height)
            for b in (SECONDARY, MAIN)
        ]
    )
    desktop = make_desktop()
    desktop._display = display
    desktop._root = root
    assert desktop._display_layout() == expected
    if version < (1, 5):
        root.xrandr_get_monitors.assert_not_called()


def test_refresh_closes_revoked_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    grant = Mock(layout=(MAIN,))
    grant.check_open.side_effect = Refused("The desktop portal closed the pointer session.")
    desktop = make_desktop(grant)
    monkeypatch.setattr(desktop, "_display_layout", lambda: (MAIN,))

    desktop.refresh_pointer_access()
    grant.close.assert_called_once()
    assert desktop.capabilities.mouse is False


def test_refresh_keeps_live_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    grant = Mock(layout=(MAIN,))
    desktop = make_desktop(grant)
    monkeypatch.setattr(desktop, "_display_layout", lambda: (MAIN,))

    desktop.refresh_pointer_access()
    grant.close.assert_not_called()
    assert desktop.capabilities.mouse is True


def test_button_release_skips_revalidation(monkeypatch: pytest.MonkeyPatch) -> None:
    grant = Mock()
    desktop = make_desktop(grant)

    def layout_changed() -> None:
        raise AssertionError("A release must not depend on the portal and layout checks.")

    monkeypatch.setattr(desktop, "_portal_pointer", layout_changed)
    desktop.button(1, down=False)
    grant.release_button.assert_called_once_with(1)
    grant.close.assert_not_called()


def test_failed_release_closes_grant_instead_of_raising() -> None:
    grant = Mock()
    grant.release_button.side_effect = Refused("The compositor disconnected the pointer session.")
    desktop = make_desktop(grant)

    desktop.button(1, down=False)  # closing the device releases its buttons
    grant.close.assert_called_once()
    assert desktop._pointer is None
