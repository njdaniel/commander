# Architecture

Commander is a modular monolith with one explicitly attached window per session. The Typer CLI
and stdio MCP server create sessions through a shared composition root. Platform drivers and
game identity policies enter through typed contracts. File artifacts live outside the checkout
by default.

| Interface | Responsibility | Alpha implementation |
| --- | --- | --- |
| PlatformBackend | Discover native windows, resolve identity and client geometry, check focus and pointer destination, report capabilities | Local X11, EWMH, X input focus and XTEST availability |
| CaptureBackend | Produce pixels with dimensions for a requested display region. A future video capability will have separate lifecycle and backpressure requirements | MSS PNG capture of the focused window's on-screen client bounds |
| InputBackend | Dispatch bounded raw keyboard and mouse events using session guards, track and release owned presses | XTEST taps, mouse move, click, and vertical scroll |
| GameAdapter | Identify a supported game window and publish supported observation fields and semantic commands | Fortress Italy executable and title policy, with an independent harness policy selected explicitly |
| GameSession | Own attachment, configuration, stop and focus state, serialization, rate limits, action deadlines, and audit | In-process session, one native backend, per-session stop latch |
| Observation | Record UTC capture time, window and geometry, artifact identity, and evidence-linked recognition with confidence | PNG metadata with an empty recognized-state collection |
| Action | Represent validated, auditable interaction intent. Future semantic intent will carry observable preconditions and outcomes | Discriminated raw move, click, key tap, and scroll models |
| ExperimentRunner | Prepare and execute repeatable condition and scenario trials, collect measurements, and surface incomplete runs | Planned interface, pending stable observation and a pilot |
| ArtifactStore | Persist screenshots, audits, and future recordings and run metadata | Per-session PNG and JSON Lines files, with UUID names |

## An interaction

1. The operator identifies a window from discovery and explicitly attaches its ID. The adapter
   validates the title and process image evidence. The session records the original ID, title,
   class, PID, and executable.
2. An action enters the session with a monotonic deadline. The session audits it before execution,
   requires current identity and focus, checks coordinate bounds and occlusion for pointer targets,
   then applies a per-session rate limit.
3. Before each input step the session checks current geometry, focus, cancellation, and the stop
   latch. A button press additionally checks the pointer's destination. Releases of Commander-owned
   keys or buttons remain available during cancellation and focus loss.
4. The audit records success, refusal, or failure by request ID. Success documents desktop dispatch.
   A fresh observation is needed to determine what changed in the game.

`PlatformBackend` validates focus while the operator selects and focuses windows manually.
Focus change and event delivery are separate desktop operations. Use a dedicated test desktop
where possible and avoid simultaneous human input during an action. See [ADR 0002](../adr/0002-desktop-boundary.md).

## Capabilities and trust

Platform capabilities describe the current desktop. Game capabilities describe what the adapter
can observe or command. A functioning keyboard backend does not imply the availability of
`pause_simulation` or `issue_order`. A title is an identity hint. Fortress Italy attachment
also checks process image evidence. X11 and local processes are inside the workstation trust
boundary. On-screen text is untrusted evidence and may contain prompt injection.

Private artifacts live in `~/.commander/sessions/<uuid>` or an explicit absolute location.
Stdout on MCP is reserved for protocol messages. Returning screenshot bytes gives the chosen MCP
client access to them, and it may send them to its model service. X11 screenshots are composed
desktop-region frames. Keep unrelated windows and notifications out of the capture area.

## Research interface

A future `ExperimentRunner` accepts an immutable run manifest that identifies the game and
version, distribution, scenario and fixtures, execution mode, configuration, environment,
repeat count, observation schedule, measurements, and stop conditions. It should emit run
and trial IDs, statuses, UTC timestamps, monotonic elapsed durations, evidence links, and
missing observations. Prefer real-time runs for continuous observation and retain WEGO for
controlled replay and analysis. Repeat measured behavior before inferring a mechanism. State
hypotheses about proprietary internals separately from results with supporting evidence.

Add a semantic command only when its prerequisites, effect, and failure can be seen and measured.
Scenario automation should use operator-owned fixtures and the game's editor UI. Keep local
release verification and research evidence private unless independently cleared for publication.

## Open decisions

- Confirm real Fortress Italy title, process metadata, client-area dimensions and keyboard
  mapping under the local Steam/Proton build and on native Windows.
- Verify whether a compositor-sanctioned Wayland integration can detect trustworthy foreground
  changes in addition to capture and input permissions.
- Measure focus-to-delivery behavior, screenshot occlusion and overlays, display scaling,
  multi-monitor layouts, and game rendering before extending desktop guarantees.
- Measure image support in the Claude Code and Codex surfaces to be used. Decide on a future
  cross-process desktop lease if concurrent clients become a requirement.
- Choose recognition, video codecs, persistent experiment schemas, and deterministic replay
  after a measured pilot. [Development queue](../backlog.md)
