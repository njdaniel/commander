"""Capture a visible desktop region into a PNG without image processing."""

from mss.base import MSS
from mss.exception import ScreenShotError
from mss.tools import to_png

from commander.interfaces import Refused, Screenshot
from commander.models import Window


class DesktopCapture:
    def grab(self, window: Window) -> Screenshot:
        bounds = window.bounds
        try:
            capture = MSS()
            with capture:
                screen = capture.monitors[0]
                if (
                    bounds.x < screen["left"]
                    or bounds.y < screen["top"]
                    or bounds.x + bounds.width > screen["left"] + screen["width"]
                    or bounds.y + bounds.height > screen["top"] + screen["height"]
                ):
                    raise Refused("The capture area must fit on the desktop.")
                pixels = capture.grab(
                    (bounds.x, bounds.y, bounds.x + bounds.width, bounds.y + bounds.height)
                )
                png = to_png(pixels.rgb, pixels.size)
                if png is None:
                    raise Refused("PNG encoding failed.")
                return Screenshot(png, pixels.width, pixels.height)
        except ScreenShotError as exc:
            raise Refused(f"Screenshot unavailable: {exc}") from exc
