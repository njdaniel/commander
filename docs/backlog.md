# Commander development backlog

Alpha 0.1 measures safe desktop interaction with a legitimate local copy of Combat Mission:
Fortress Italy. Use the immediate queue in order unless a ticket says it can proceed independently.
Dependencies indicate required evidence or functionality. Keep actual game interaction on a local
workstation and attach only shareable summaries to public issues.

## GitHub labels

| Label | Color | Description |
| --- | --- | --- |
| epic | 5319E7 | Coordinates a major deliverable |
| feature | 0E8A16 | Product capability |
| bug | D73A4A | Behavior that needs correction |
| research | 7057FF | Controlled study or literature review |
| spike | FBCA04 | Time-bounded technical investigation |
| architecture | 1D76DB | Design, contracts, and decisions |
| documentation | 0075CA | Guides, references, and examples |
| testing | BFDADC | Automated or workstation verification |
| ci | 0366D6 | Hosted build and automation |
| platform | C5DEF5 | Desktop or OS integration |
| platform:linux | C2E0C6 | Linux desktop behavior |
| platform:windows | C2E0C6 | Windows desktop behavior |
| priority:p0 | B60205 | Alpha readiness or input safety gate |
| priority:p1 | D93F0B | Next engineering work |
| game:fortress-italy | 006B75 | Combat Mission Fortress Italy |

## Epics

### E01 Engineering foundation
Labels: epic, architecture, ci
Depends: —
- Maintain an installable, typed Python package, documented contracts, and locked Linux/Windows CI.
- Accept when both hosted operating system jobs pass without installing a game.

### E02 Desktop interaction
Labels: epic, platform, testing
Depends: E01
- Implement platform discovery and safety gates with a separately controlled desktop harness.
- Accept when discovery, attach/revalidation, focus refusal, cleanup, and local stop are exercised on each supported desktop.

### E03 Capture and recording
Labels: epic, feature, testing
Depends: E02
- Provide visual evidence with timestamps and geometry. Evaluate video after screenshot integrity is measured.
- Accept when a test target produces traceable screenshots and any supported recording path measures dropped frames and stop behavior.

### E04 MCP and CLI
Labels: epic, feature, documentation
Depends: E01, E02, E03
- Maintain a local tool contract and a CLI sharing one execution policy.
- Accept when SDK protocol tests pass, CLI paths are documented, and local client verification records image-capability differences.

### E05 Combat Mission adapter
Labels: epic, feature, game:fortress-italy
Depends: E02, E03
- Observe Fortress Italy-specific identity and supported capabilities on real installations.
- Accept when a recorded local run reaches an available battle and performs one visible control action with audit evidence.

### E06 Perception and state recognition
Labels: epic, research, game:fortress-italy
Depends: E03, E05
- Evaluate visual recognition on annotated, permissible data. Keep inferred fields linked to evidence.
- Accept when a baseline reports error and calibration, including unknown and ambiguous observations.

### E07 Semantic game commands
Labels: epic, feature, game:fortress-italy
Depends: E05, E06
- Start with a bounded camera or simulation command with observable preconditions and postconditions.
- Accept when the command reports success only on observable confirmation and handles an unknown state.

### E08 Scenario editor automation
Labels: epic, spike, game:fortress-italy
Depends: E05, E06, E07
- Discover the legal editor workflow and validation points using independently authored fixtures.
- Accept when a small editor workflow round-trips a permitted test scenario with verification and safe abort.

### E09 Experiment framework
Labels: epic, architecture, research
Depends: E03, E05
- Design run manifests, repetitions, evidence IDs, and resumable result storage after a pilot.
- Accept when repeated trials produce comparable manifests and incomplete runs are identifiable.

### E10 Tactical behavior research
Labels: epic, research, game:fortress-italy
Depends: E06, E09
- Pilot observable in-game behavior. Future topics include soldier autonomy, cover, cohesion, suppression, morale, recovery, veterancy, leadership, weapon roles, spotting, movement, pathfinding, fire-team coordination, and real-time versus WEGO.
- Accept when the pilot reports repeat count, conditions, uncertainty and evidence, and separates observations from hypotheses about the simulation.

### E11 Autonomous gameplay
Labels: epic, feature, research
Depends: E07, E09
- Evaluate bounded, interruptible in-game controllers.
- Accept when a baseline replays its observations and actions with explicit stop conditions and measurable outcomes.

### E12 Local AI integration
Labels: epic, spike
Depends: E04, E06
- Compare local inference for observation and command proposals using a small evidence set.
- Accept when the prototype reports latency, accuracy, and abstention while executing through existing safety gates.

### E13 Comparative benchmarking
Labels: epic, research, architecture
Depends: E09, E10, E11
- Compare a shared observable behavior across independently verified adapters.
- Accept when a reproducible report documents measurement differences and comparability limits.

### E14 Documentation and distribution
Labels: epic, documentation, ci
Depends: E01, E04, E05
- Maintain setup, compatibility, contribution, and release documentation.
- Accept when a clean installation reproduces the harness checks and release notes distinguish verified and pending platforms.

## Immediate queue

### A01 Verify Fortress Italy on a native X11 workstation
Labels: priority:p0, spike, platform, platform:linux, testing, game:fortress-italy
Depends: E02, E05 (foundation)
- Launch a legitimate copy normally in windowed mode. Record game build, Steam/Proton version, session type, window title, class, executable evidence and geometry.
- Attach the game while rejecting the launcher. Capture a focused frame, switch focus and confirm refusal, then test the local emergency latch.
- Accept when the local run records each outcome with timestamps and reports any unsupported window metadata or rendering mode.

### A02 Run the menu-to-battle Alpha demonstration
Labels: priority:p0, testing, game:fortress-italy
Depends: A01
- Ask an agent to attach, observe, navigate the visible menu, and load an available battle. Confirm one camera or control action through new evidence.
- Accept when the audit and observations establish each step, game build and chosen battle are recorded, and the run ends with the session stopped.

### A03 Verify Wayland focus and portal permissions
Labels: priority:p0, spike, platform, platform:linux, architecture
Depends: E02 (foundation)
- Record the runtime compositor and installed portal capabilities. Explore compositor-supported focus identity, portal consent, and input delivery for native and XWayland targets independently.
- Accept with a reproducible harness test that fails closed on native focus theft and permission revocation, or a documented reason to keep input disabled.

### A04 Implement and validate Windows desktop interaction
Labels: priority:p1, feature, platform, platform:windows, testing
Depends: E02 (framework)
- Verify window ownership, DPI-aware client coordinates, pointer ownership, foreground transitions and input integrity limits using an independent test window.
- Accept when harness capture, bounded input, focus refusal and emergency stop pass on Windows, and the guide records the tested display settings.

### A05 Verify image delivery in Claude Code and Codex
Labels: priority:p1, testing, documentation
Depends: E04 (stdio contract)
- Check tool discovery, image interpretation with a synthetic test pattern, and transcript rendering independently for each local client.
- Accept when the guide records client version, surface, result and local artifact fallback.

### A06 Prototype recognition from labeled Fortress Italy frames
Labels: priority:p1, spike, research, game:fortress-italy
Depends: A01, A02
- Label a small private sample across menus, loading and active battles. Include ambiguous and unknown frames and compare simple template or OCR approaches.
- Accept with a confusion matrix, false-positive measurements, confidence thresholds and a decision on the smallest suitable dependency.

### A07 Measure capture integrity before enabling recording
Labels: priority:p1, spike, testing, platform
Depends: A01
- Vary window placement, scaling, occlusion and graphics settings with a test window and the game.
- Accept with repeatable capture measurements, privacy boundaries, and a documented choice of recording backend or reason to defer.
