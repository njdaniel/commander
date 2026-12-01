# ADR 0006 · Match XWayland pointer regions to active monitors

Status: Accepted for Alpha 0.1

Match each unscaled region on a compositor-granted absolute pointer device to an active
RandR monitor by origin and size. Send desktop-wide XWayland coordinates directly to
libei, and refuse points in gaps between outputs. Keep the root-sized single-region
fallback on XWayland servers without RandR 1.5 monitor information.

Recheck the display layout before pointer dispatch and close the portal session if it
changes. The operator can request a new grant for the new layout. The existing window
identity, focus, stacking, and pointer destination checks in
[ADR 0005](0005-xwayland-portal-pointer.md) still apply.

Exact geometry matching supports uneven arrangements without guessing how to translate
coordinates. It requires one device that exposes motion, buttons, and scroll for all
active outputs. Scaled regions and portal layouts that differ from RandR are refused.
