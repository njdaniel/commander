# ADR 0005 · Use compositor-granted pointer input on XWayland

Status: Accepted for Alpha 0.1

Keep the native X11 XTEST backend. On XWayland, send pointer moves, buttons, and scrolls
to the compositor over a libei connection obtained from the public XDG Remote Desktop
portal. Request pointer access only for an explicitly attached, validated window. The
operator grants access in the portal dialog. Close access on detach, stop, or process
exit. Request only the pointer device and do not request screen sharing or persistence.

Require one unscaled absolute input region at the origin matching the XWayland root
window size. Check game identity, keyboard focus, and X11 window stacking before every
action. For button and scroll dispatch, confirm that the compositor delivered the
requested coordinates to XWayland and that XWayland reports the pointer over the
attached game. In a nested COSMIC test, a native layer-shell overlay left keyboard focus
on the game but caused XWayland to report no child under the compositor pointer.
Reject input in that state. Preserve the shared-desktop race described in
[ADR 0002](0002-desktop-boundary.md).

The isolated Pop!_OS test used `cosmic-comp` build `0681eaf`,
`xdg-desktop-portal-cosmic` 1.11.0, and XWayland 24.1.13. The MCP test covered consent,
move, click, scroll, native overlay refusal, and session stop on one unscaled output.

Wait for the operator's answer without holding the session lock, so status, stop, detach,
and release calls stay responsive while the prompt is open. The portal wait touches only
its own D-Bus and libei connections. Before installing the grant, recheck cancellation,
stop state, and the attached window identity, and close the grant if any check fails.
Close the grant on every path that stops the session, including a failed input release
and an unreadable stop latch. libei reports a disconnected, paused, or removed device
once. Latch that failure so later sends refuse instead of reaching a dead device, and
close the grant. Recheck the grant when reporting session status, so a grant revoked from
the desktop no longer reports the mouse as available. Send a button release without the
portal and layout checks that guard new input. If the release cannot be sent, close the
grant, which releases the device's pressed buttons, instead of stopping the session.

This replaces the XWayland pointer decision in [ADR 0004](0004-xwayland-keyboard-input.md).
The portal API grants a desktop pointer, so the session still owns target validation.
Use the direct `ConnectToEIS` path to check device capabilities, geometry, and removal.
The older COSMIC portal lacks the Remote Desktop interface and keeps observation and
opt-in keyboard taps available.
