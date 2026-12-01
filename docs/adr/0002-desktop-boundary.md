# ADR 0002 · Gate desktop actions on attached window identity and focus

Status: Accepted for Alpha 0.1

Alpha selects local native X11 and uses EWMH discovery with X server focus checks. XTEST input
and MSS capture share the client-area desktop coordinate system. XWayland supports observation
through the focused X11 client drawable. Native Wayland windows and XWayland input require
compositor-specific verification. Windows is a packaging and mock
CI target while its DPI, process ownership, foreground and input behavior are verified separately.

Use explicit window selection plus game-matching evidence. Never force foreground or reach into
the game process. Bound each action to a key tap, click, pointer move, or up to five scroll steps.
Check focus and coordinates before dispatch and recheck focus and pointer destination before
pressing a button. Track owned presses before issuing their down events so cleanup can release
them after a raised exception. Store a per-session out-of-band stop latch which works from a
separate terminal and blocks the next guarded input step even if tool requests are queued.

XTEST sends global input. An OS focus or pointer change can still race input delivery. A server
stall can block a synchronous desktop call, so the monotonic deadline limits new input steps;
it cannot interrupt a stalled call. Abrupt process termination can prevent cleanup. Stop is
per session and the operator should run one controlling session per desktop. Document actual
game behavior separately from synthetic verification.

See [desktop and game investigation](../architecture/desktop-spike.md).
