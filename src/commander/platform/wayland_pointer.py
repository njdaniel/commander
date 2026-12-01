"""Request a mouse-only Remote Desktop session through the desktop portal."""

# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
from collections import deque
from contextlib import ExitStack
from typing import Any
from uuid import uuid4

from jeepney import DBusAddress, MatchRule, new_method_call
from jeepney.fds import FileDescriptor
from jeepney.io.blocking import DBusConnection, open_dbus_connection
from jeepney.wrappers import DBusErrorResponse, unwrap_msg

from commander.interfaces import Refused
from commander.models import Bounds
from commander.platform.emulated_pointer import EmulatedPointer

DESTINATION = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
REMOTE_DESKTOP = "org.freedesktop.portal.RemoteDesktop"
SESSION = "org.freedesktop.portal.Session"
REQUEST = "org.freedesktop.portal.Request"
POINTER = 2


class WaylandPointer:
    def __init__(self, layout: tuple[Bounds, ...]) -> None:
        self.layout = layout
        self._connection: DBusConnection = open_dbus_connection(enable_fds=True)
        self._filters = ExitStack()
        self._closed: deque[Any] = deque(maxlen=1)
        self._pointer: EmulatedPointer | None = None
        try:
            self._open()
        except BaseException:
            self.close()
            raise

    def _open(self) -> None:
        properties = DBusAddress(PATH, DESTINATION, "org.freedesktop.DBus.Properties")
        try:
            ((_, available),) = self._call(
                properties, "Get", "ss", (REMOTE_DESKTOP, "AvailableDeviceTypes")
            )
        except DBusErrorResponse as exc:
            raise Refused(
                "The desktop portal does not expose Remote Desktop pointer access."
            ) from exc
        if not available & POINTER:
            raise Refused("The desktop portal has no emulated pointer device.")

        self._owner = self._connection.bus_proxy.GetNameOwner(DESTINATION, _timeout=2)[0]
        self._address = DBusAddress(PATH, self._owner, REMOTE_DESKTOP)
        result = self._request(
            "CreateSession", "a{sv}", (), {"session_handle_token": ("s", self._token())}
        )
        _, path = result["session_handle"]
        session_closed = MatchRule(
            type="signal", sender=self._owner, interface=SESSION, member="Closed", path=path
        )
        self._connection.bus_proxy.AddMatch(session_closed, _timeout=2)
        self._filters.enter_context(self._connection.filter(session_closed, queue=self._closed))
        self._request("SelectDevices", "oa{sv}", (path,), {"types": ("u", POINTER)})
        result = self._request("Start", "osa{sv}", (path, ""), {}, timeout=30)
        if result.get("devices") != ("u", POINTER):
            raise Refused("The portal did not grant pointer-only access.")
        (fd,) = self._call(self._address, "ConnectToEIS", "oa{sv}", (path, {}))
        if not isinstance(fd, FileDescriptor):
            raise Refused("The portal did not return an emulated input connection.")
        self._pointer = EmulatedPointer(fd.to_raw_fd(), self.layout)

    def _call(
        self, address: DBusAddress, method: str, signature: str, body: tuple[Any, ...]
    ) -> tuple[Any, ...]:
        message = new_method_call(address, method, signature, body)
        return unwrap_msg(self._connection.send_and_get_reply(message, timeout=3))

    @staticmethod
    def _token() -> str:
        return "commander_" + uuid4().hex

    def _request(
        self,
        method: str,
        signature: str,
        body: tuple[Any, ...],
        options: dict[str, tuple[str, str | int]],
        *,
        timeout: float = 3,
    ) -> dict[str, tuple[str, Any]]:
        token = self._token()
        sender = self._connection.unique_name[1:].replace(".", "_")
        path = f"{PATH}/request/{sender}/{token}"
        rule = MatchRule(
            type="signal", sender=self._owner, interface=REQUEST, member="Response", path=path
        )
        self._connection.bus_proxy.AddMatch(rule, _timeout=2)
        with self._connection.filter(rule) as replies:
            (actual,) = self._call(
                self._address, method, signature, (*body, {**options, "handle_token": ("s", token)})
            )
            if actual != path:
                raise Refused("The portal returned an unexpected permission request.")
            try:
                response, data = self._connection.recv_until_filtered(replies, timeout=timeout).body
            except TimeoutError as exc:
                raise Refused("The portal permission request timed out.") from exc
        if response != 0:
            raise Refused("Pointer access was denied or cancelled by the desktop portal.")
        return data

    def check_open(self) -> EmulatedPointer:
        # This drains portal signals before each input and verifies the original service is alive.
        (owner,) = self._connection.bus_proxy.GetNameOwner(DESTINATION, _timeout=0.25)
        if self._closed or owner != self._owner or self._pointer is None:
            raise Refused("The desktop portal closed the pointer session.")
        self._pointer.check_ready()
        return self._pointer

    def release_button(self, button: int) -> None:
        if self._pointer is None:
            raise Refused("The desktop pointer session is closed.")
        self._pointer.button(button, False)

    def close(self) -> None:
        try:
            if self._pointer is not None:
                self._pointer.close()
                self._pointer = None
        finally:
            # Disconnecting revokes the portal session owned by this private bus connection.
            self._filters.close()
            self._connection.close()
