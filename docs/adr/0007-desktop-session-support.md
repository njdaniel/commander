# ADR 0007 · Rank COSMIC, KDE Plasma, and X11 desktop sessions

Status: Accepted for Alpha 0.1

Treat COSMIC on Wayland as the primary operator desktop, native X11 as the reference and
fallback session, and KDE Plasma on Wayland as unverified. Games run through Proton under
XWayland on both Wayland desktops. Commander does not drive native Wayland windows.

| Session | Input path | Verification | Main risk |
| --- | --- | --- | --- |
| COSMIC, Wayland | Portal pointer through libei ([ADR 0005](0005-xwayland-portal-pointer.md)), opt-in XTEST keys ([ADR 0004](0004-xwayland-keyboard-input.md)) | Nested test and an operator desktop test window check | Fast-moving compositor and portal |
| Native X11 | XTEST keys and pointer ([ADR 0002](0002-desktop-boundary.md)) | Isolated Xvfb test in CI | Global input with no compositor consent |
| KDE Plasma, Wayland | Same portal and XWayland paths as COSMIC | None | Portal, XWayland input, and scaling defaults unknown |

COSMIC is the operator's daily desktop. The test window check on it used `cosmic-comp`
build `0681eaf`, `xdg-desktop-portal-cosmic` 1.11.0, and XWayland 24.1.13 on two outputs
at 100% scale. Attach, capture, keyboard taps, portal clicks and scrolls, refusal behind a
native window, and emergency stop behaved as documented. The operator approves one portal
prompt for the pointer and, when XWayland runs with `-enable-ei-portal`, another for
keyboard taps. The check could not cover a window kept above a focused target, because
COSMIC offered no always-on-top control. Rerun the check after updating `cosmic-comp`,
`xdg-desktop-portal-cosmic`, or XWayland, and record changed behavior in a new ADR.

Native X11 needs no portal prompts and has automated coverage, so it serves as the reference
behavior. XTEST input is global and any X client can observe or inject input. Commander's
identity, focus, stacking, and stop checks are then the only target safeguards. X11 also
handles multiple outputs with different refresh rates poorly, which matters for the
operator's 165 Hz and 60 Hz monitors. Use an X11 session when a Wayland update breaks
input, not as the default.

Plasma uses the same XDG Remote Desktop portal interface, so the portal pointer backend
targets it without platform-specific code. Neither its portal implementation, its XWayland
keyboard routing, nor its handling of absolute pointer regions has been tested. Plasma
may apply fractional scaling by default on high-density displays, which [ADR 0006](0006-match-xwayland-pointer-regions-to-active-monitors.md)
refuses. Treat Plasma as unsupported until an operator completes the test window check in
the [local setup guide](../guides/local-setup.md) on 100% scaling. Plasma's always-on-top
control would also allow the covered-but-focused check that COSMIC could not run. Record
the result in a new ADR before relying on Plasma.
[ADR 0008](0008-kde-plasma-test-window-results.md) records that check in a virtual machine.

Keep shared interfaces independent of the compositor. Add compositor-specific code only
when a verified behavior requires it, and document that tradeoff in its own ADR.
