# ADR 0008 · Accept KDE Plasma on Wayland for test window use

Status: Accepted for Alpha 0.1

Move KDE Plasma on Wayland from unverified to verified for the test window. Keep the
game, real GPUs, multiple outputs, and scaled outputs unverified on Plasma. This updates
the Plasma decision in [ADR 0007](0007-desktop-session-support.md).

The check ran in a KDE neon User Edition virtual machine built on Ubuntu 24.04, the same
base as the operator's Pop!_OS desktop. It used Plasma and KWin 6.8.1,
`xdg-desktop-portal-kde` 6.8.1, XWayland 24.1.8, and libei 1.6.0 on one virtio output at
100% scale. The operator steps from the [local setup guide](../guides/local-setup.md) were
driven through the VM's virtual input.

Attach, capture, keyboard taps, portal clicks and scrolls, refusal behind a focused native
window, and emergency stop behaved as on COSMIC. The stop closed the portal grant, and
Plasma removed its remote control indicator. All 24 audited requests paired with outcomes.

KWin starts XWayland without `-enable-ei-portal`. The first XTEST tap reached the focused
test window without a portal prompt, so the separate keyboard approval in
[ADR 0004](0004-xwayland-keyboard-input.md) is specific to COSMIC. Plasma's pointer prompt
reads "Remote Control Requested", names an unidentifiable application, and states that it
may move the pointer and type keystrokes. Commander still requests only the pointer device.
Tell operators to expect that wording rather than to read it as a broader request.

Plasma also allowed the check that COSMIC could not run. With a native window kept above
the focused test window, every click, scroll, and move was refused because XWayland could
not verify the pointer position, and no button press was sent. The same state still
allowed two actions:

- A key tap reached the focused, covered window. Keyboard input follows focus, so the
  focus check is the only safeguard for keys.
- A screenshot succeeded and showed the window's own content, not the covering window.
  XWayland capture reads the client drawable, as [ADR 0002](0002-desktop-boundary.md)
  describes, so a screenshot does not prove the game is visible.

Both apply to any XWayland desktop. Do not treat a successful capture as evidence of
visibility. Before relying on keys while another window may cover the game, add a
compositor-side occlusion check or require a pointer-verified target first, and record
that change in its own ADR.

A virtual GPU cannot exercise the operator's NVIDIA driver or run the game. Before relying
on Plasma for a game, repeat the check on hardware with two outputs at 100% scale and
record the result.
