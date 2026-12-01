import os
from operator import attrgetter
from unittest.mock import Mock

import pytest

from commander.interfaces import Refused
from commander.models import Bounds
from commander.platform.emulated_pointer import EmulatedPointer

MAIN = Bounds(x=0, y=0, width=3440, height=1440)
SECONDARY = Bounds(x=3440, y=0, width=1920, height=1200)


@pytest.fixture
def libei(monkeypatch: pytest.MonkeyPatch) -> Mock:
    library = Mock()

    def setup(_context: int, fd: int) -> int:
        os.close(fd)
        return 0

    library.ei_setup_backend_fd.side_effect = setup
    library.ei_get_event.return_value = None
    library.ei_get_event.side_effect = [1, None]
    library.ei_event_get_type.return_value = 8  # EI_EVENT_DEVICE_RESUMED
    library.ei_region_get_physical_scale.return_value = 1.0
    monkeypatch.setattr("commander.platform.emulated_pointer.CDLL", Mock(return_value=library))
    monkeypatch.setattr(
        "commander.platform.emulated_pointer.select", Mock(return_value=([], [], []))
    )
    return library


def advertise_regions(libei: Mock, *regions: Bounds) -> None:
    def get_region(_device: int, index: int) -> Bounds | None:
        return regions[index] if index < len(regions) else None

    libei.ei_device_get_region.side_effect = get_region
    libei.ei_region_get_x.side_effect = attrgetter("x")
    libei.ei_region_get_y.side_effect = attrgetter("y")
    libei.ei_region_get_width.side_effect = attrgetter("width")
    libei.ei_region_get_height.side_effect = attrgetter("height")


def test_two_outputs_use_desktop_coordinates_and_exclude_gaps(libei: Mock) -> None:
    advertise_regions(libei, SECONDARY, MAIN)
    pointer = EmulatedPointer(os.open(os.devnull, os.O_RDONLY), (MAIN, SECONDARY))
    libei.ei_get_event.side_effect = None
    try:
        pointer.move(3439, 1439)
        pointer.move(3440, 1199)
        with pytest.raises(Refused, match="outside the active XWayland outputs"):
            pointer.move(3440, 1200)
        device = libei.ei_device_ref.return_value
        assert [call.args for call in libei.ei_device_pointer_motion_absolute.call_args_list] == [
            (device, 3439, 1439),
            (device, 3440, 1199),
        ]
    finally:
        pointer.close()


@pytest.mark.parametrize(
    "regions, scale",
    [
        ((MAIN,), 1.0),
        ((MAIN, SECONDARY, SECONDARY), 1.0),
        ((MAIN, Bounds(x=3000, y=0, width=1920, height=1200)), 1.0),
        ((MAIN, SECONDARY), 1.25),
    ],
)
def test_refuses_incompatible_pointer_layout(
    libei: Mock, regions: tuple[Bounds, ...], scale: float
) -> None:
    advertise_regions(libei, *regions)
    libei.ei_region_get_physical_scale.return_value = scale
    with pytest.raises(Refused, match="matched the active, unscaled XWayland outputs"):
        EmulatedPointer(os.open(os.devnull, os.O_RDONLY), (MAIN, SECONDARY))
    libei.ei_device_start_emulating.assert_not_called()


@pytest.mark.parametrize(
    "event_type, reason",
    [(2, "disconnected"), (6, "paused or removed"), (7, "paused or removed")],
)
def test_lost_device_refuses_every_later_send(libei: Mock, event_type: int, reason: str) -> None:
    advertise_regions(libei, MAIN)
    pointer = EmulatedPointer(os.open(os.devnull, os.O_RDONLY), (MAIN,))
    device = libei.ei_device_ref.return_value
    libei.ei_event_get_device.return_value = device
    libei.ei_event_get_type.return_value = event_type
    # No events before the move; the loss arrives while the move is being sent.
    libei.ei_get_event.side_effect = [None, 1, None]
    try:
        with pytest.raises(Refused, match=reason):
            pointer.move(10, 10)
        assert pointer.failed
        # libei has already delivered and freed the event. The failure must still hold.
        for later in (pointer.check_ready, lambda: pointer.button(1, True)):
            with pytest.raises(Refused, match=reason):
                later()
        libei.ei_device_button_button.assert_not_called()
    finally:
        pointer.close()


def test_missing_libei_symbol_is_a_clear_refusal(libei: Mock) -> None:
    del libei.ei_device_scroll_discrete
    with pytest.raises(Refused, match="lacks ei_device_scroll_discrete"):
        EmulatedPointer(os.open(os.devnull, os.O_RDONLY), (MAIN,))
