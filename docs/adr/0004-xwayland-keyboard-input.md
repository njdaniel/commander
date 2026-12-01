# ADR 0004 · Opt in to keyboard taps on XWayland

Status: Accepted for Alpha 0.1

Enable keyboard taps on XWayland when the operator starts the MCP server with
`--xwayland-keyboard` and the display advertises XTEST. Use the existing attachment,
identity, active-window, keyboard-focus, rate-limit, and stop checks. Require an
operator to verify key delivery and focus loss on their compositor with the test
window before trying a game.

In a nested COSMIC session running on Xvfb, an XWayland test window received XTEST
keyboard and button events. Focus transfer to a native Wayland window cleared the
active X window and X keyboard focus. XTEST pointer motion changed the coordinates
inside XWayland while the outer cursor held its position. A direct XTEST click could
still reach an X window underneath a native Wayland window. The X11 pointer checks
therefore lack compositor-side evidence for the visible target. Keep pointer actions
disabled on XWayland until a compositor-specific backend can verify the target.

The nested test establishes behavior for one COSMIC and XWayland combination. Portal
configuration can change how XTEST events reach the compositor. A window focus change
can still race delivery as described in [ADR 0002](0002-desktop-boundary.md).

A later test window check on an operator's Pop!_OS COSMIC desktop used `cosmic-comp`
build `0681eaf`, `xdg-desktop-portal-cosmic` 1.11.0, and XWayland 24.1.13. XWayland ran
with `-enable-ei-portal`, so it forwards XTEST events to the compositor over libei only
after the Remote Desktop portal grants access. The first tap opened a portal prompt that
briefly took focus. The tap did not reach the window, and the session logged it as
dispatched. After the operator approved the prompt, taps reached the focused test window.
Focus loss to a native Wayland window refused input.

This grant belongs to XWayland and is separate from the Commander pointer grant in
[ADR 0005](0005-xwayland-portal-pointer.md). Commander cannot observe it. Require the
operator to approve the XWayland prompt during the test window check and confirm a tap
by screenshot before trying a game. A dispatched tap remains unverified until visual
evidence shows the response.
