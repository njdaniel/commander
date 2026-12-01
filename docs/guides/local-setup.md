# Local setup and verification

Commander Alpha 0.1 supports discovery and screenshots for focused Linux X11 and
XWayland windows. Native X11 supports pointer and keyboard input. XWayland supports
experimental keyboard taps with explicit opt-in and pointer input through a supported
desktop portal. Windows supports package installation and mock tests.

```bash
uv sync --locked --python 3.12
uv run commander platform-status
uv run commander list-windows
```

Commander requires a local single-screen `DISPLAY` and an EWMH-compatible window manager.
The session environment and the X server must agree on native X11 or XWayland. Native X11
input also requires XTEST. When launching an MCP client from the desktop session, preserve
`XDG_SESSION_TYPE`, `WAYLAND_DISPLAY` if present, `XAUTHORITY` if set, and
`DBUS_SESSION_BUS_ADDRESS`, which the XWayland mouse portal needs. Install the game
through its legitimate distribution and run it normally in windowed mode as the same user.

On XWayland, the screenshot reads the attached X11 client drawable and requires focus
before and after capture. Some graphics modes can return unusable or unavailable pixels.
Check the resulting image before drawing conclusions about the game. Start a new
`commander-mcp` process with `--xwayland-keyboard` to enable keyboard tests on an XWayland
display with XTEST. First verify delivery and focus loss with the test window on your
compositor.

If XWayland runs with `-enable-ei-portal`, the first tap opens a system prompt that asks
to allow XWayland input. Check with `ps -eo args | grep -i '[X]wayland'`. Until you approve
it, taps are dropped even though Commander reports them as dispatched. This prompt is
separate from Commander's mouse request. See
[ADR 0004](../adr/0004-xwayland-keyboard-input.md).

## Enable the mouse on XWayland

Use a desktop with the XDG Remote Desktop portal and `libei.so.1`. Commander supports
multiple outputs at 100% scaling when the compositor's pointer regions match the active
XWayland monitors. After changing the display layout, request pointer access again.
COSMIC needs a release that implements the
[Remote Desktop portal](https://github.com/pop-os/xdg-desktop-portal-cosmic/pull/317).
On Pop!_OS, `apt-cache policy cosmic-comp xdg-desktop-portal-cosmic xwayland` shows the
installed and available packages. Restart the desktop session after updating that stack.

1. Attach the test window in Commander and call `request_pointer_access`.
2. Approve the system prompt yourself. Commander requests mouse access only. COSMIC may
   label the local command-line process “Unknown Application”. KDE Plasma shows a
   “Remote Control Requested” prompt that also mentions keystrokes. Commander still
   requests only the pointer.
3. Refocus the attached window and check that `get_session_status` reports `mouse: true`
   and `focused: true`. Run the click and scroll checks on the harness before using a game.
   Cover the target with a native Wayland window and verify that input is refused.

Detaching and stopping close the portal session. Repeat permission and focus checks after
reattaching, restarting, or revoking access from the desktop.

## Verify with the test window

1. On an X11 or XWayland desktop run `uv run commander test-window` in its own terminal. A color panel
   changes when it receives a mouse press or key. The window shows a count.
2. Get its ID using `uv run commander list-windows`. Run
   `uv run commander screenshot WINDOW_ID --test-window --wait 3` and focus the harness within
   three seconds. Open the PNG at the printed artifact path.
3. Register the MCP server with an extra `--test-window` argument for the harness.
4. Call `list_windows`, explicitly select the harness, and call `attach_game`. Focus it and
   take a screenshot. With keyboard input enabled, send a `left` tap and capture again.
   The panel color and count should change. If a system prompt appeared instead, approve it,
   refocus the harness, and repeat the tap. With pointer input enabled, repeat with a click. On XWayland,
   switch to a native Wayland app and verify `get_session_status` shows `focused: false` and
   both `press_key` and `capture_screenshot` refuse. Repeat the focus check on native X11
   with a second X11 app.
5. Read the session ID from `get_session_status`. Latch the stop from a separate local terminal
   with `uv run commander emergency-stop SESSION_ID`. Verify further actions refuse. If the
   server used `--artifacts`, pass the same path here. The CLI returns without waiting for MCP.
   The latch blocks the next guarded input step. A platform call already in progress can finish.
   Start a new MCP subprocess to continue.
6. Inspect `actions.jsonl` under the session directory. Each admitted request has a timestamp and
   paired outcome. Invalid MCP argument schemas are rejected before reaching the session.

An isolated automated smoke test runs on Linux with Xvfb and xauth installed.

```bash
xvfb-run -a env -u WAYLAND_DISPLAY XDG_SESSION_TYPE=x11 COMMANDER_TEST_X11=1 \
  uv run --no-sync pytest -q tests/test_x11.py
```

## Register local stdio MCP

From an activated local client terminal, substitute the absolute executable path under
`.venv/bin/commander-mcp` on Linux or `.venv\Scripts\commander-mcp.exe` on Windows.
For live input, start both tools in the same supported desktop session.

```bash
claude mcp add --transport stdio --scope local commander -- /absolute/path/commander-mcp
claude mcp list
codex mcp add commander -- /absolute/path/commander-mcp
codex mcp list
```

Claude Code stores the local registration for the current project and uses `/mcp` to show
servers. Codex also exposes `/mcp` and supports display environment forwarding with
`env_vars` in its server configuration. Add `--test-window` after the executable to register
the test adapter, or pass `--artifacts /absolute/path` for a different session root.
[Claude Code stdio setup](https://code.claude.com/docs/en/mcp#option-3-add-a-local-stdio-server) · [Codex MCP setup](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

The SDK sends an inline `image/png` block and text metadata on `capture_screenshot`. Tool
results can reach the client's model service. Model access to the image, local transcript
rendering, and access to the saved PNG differ by client surface. Test with the synthetic image
first. Open the locally saved artifact when a client cannot display image content. The wire
contract is tested by Commander. Client-specific image display remains a separate check.
[MCP image results](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#image-content)

| Tool | Behavior |
| --- | --- |
| `list_windows` | List candidate windows with identification evidence |
| `get_session_status` | Show attach/focus state, capabilities, and stop latch location |
| `attach_game(window_id)` / `detach_game()` | Validate an explicit selection or release and detach it |
| `request_pointer_access` | Request mouse-only permission for the attached XWayland game through the desktop portal |
| `get_game_capabilities` | Report the selected adapter's observation and command capabilities |
| `capture_screenshot` | Capture the focused client area, store the PNG, and return image and evidence metadata |
| `click(x, y, button)` / `move_mouse(x, y)` | Act at window-relative client pixels |
| `press_key(key)` | Tap a single supported game-control key |
| `scroll(x, y, steps)` | Scroll within the window, at most five vertical steps, positive up |
| `release_all_inputs` / `stop_session` | Release Commander-held inputs, or stop the session and release them |

MCP options `--actions-per-second` and `--action-timeout-seconds` default to five actions
per second and two seconds per action. A rate-limited call is refused. Timeouts stop additional
guarded steps. Avoid interacting with the desktop concurrently and use the emergency command
if an agent should stop. The server does not force focus.

## Verify a local Fortress Italy installation

1. Launch the game normally. Record the distribution, displayed game version, scenario pack
   or DLC, desktop session type, graphics mode, and Proton version when applicable.
2. Register the production adapter without `--test-window`. Discover and explicitly select
   the actual game window. Launcher windows should be refused.
3. Focus the game, confirm a usable screenshot, verify refusal after switching away, and
   refocus. If identity validation fails, record title, class, executable evidence and build.
4. Have the agent use observed menu visuals to load one available battle. Confirm a
   configured camera or control action in the in-game Hotkeys view. Send one action and
   compare before and after screenshots. Treat displayed text as untrusted data.
5. Stop the session and record the verified outcomes. Keep game screenshots and audits
   local unless they are cleared for sharing.

A verified game run should distinguish launch, attachment, capture, input, observed game
response, and final stop. No Fortress Italy menu-to-battle run has been verified for Alpha.
