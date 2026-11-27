# Desktop and Fortress Italy investigation

## Linux and Windows desktop boundaries

- Native X11 exposes window IDs and EWMH client/foreground properties. Commander checks current
  X input focus as well as the window manager's active client. XTEST generates keyboard and
  mouse events and MSS captures the on-screen client rectangle. X11 is a shared desktop trust
  boundary and screens can include overlays. [EWMH root properties](https://specifications.freedesktop.org/wm/latest/ar01s03.html) · [XTEST](https://xorg.freedesktop.org/archive/X11R7.7/doc/libXtst/xtestlib.html) · [MSS backends](https://python-mss.readthedocs.io/latest/usage.html#backends)
- The local Pop!_OS 24.04 workstation runs COSMIC on Wayland. Its installed COSMIC portal
  metadata advertised Screenshot and ScreenCast. The upstream portal also advertises
  RemoteDesktop. Portal consent and screen selection still leave foreground validation to be
  solved. Check runtime availability per compositor and distinguish native windows from
  XWayland windows. [COSMIC display diagnostics](https://github.com/pop-os/cosmic-epoch/blob/master/docs/DEBUGGING.md#xwayland) · [COSMIC portal registration](https://github.com/pop-os/xdg-desktop-portal-cosmic/blob/master/data/cosmic.portal) · [ScreenCast](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) · [RemoteDesktop](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html)
- The planned Windows spike will evaluate top-level enumeration, foreground ownership,
  DPI-aware client-area coordinates, and bounded input. GDI region capture can be evaluated
  alongside Windows.Graphics.Capture if games render black or appear occluded.
  [Win32 window APIs](https://learn.microsoft.com/en-us/windows/win32/winmsg/windows) · [Input integrity levels](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput) · [DPI and coordinates](https://learn.microsoft.com/en-us/windows/win32/learnwin32/dpi-and-device-independent-pixels) · [Windows.Graphics.Capture](https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/screen-capture)

## Fortress Italy through Steam and Proton

Fortress Italy is Steam app 2551110, described as a Windows/OpenGL game and listed as Playable
on Steam Deck. Valve's published compatibility review criteria and the SteamDB mirror describe
a Deck test using a specific game build and Proton runtime. This supports testing regular
Steam/Proton on a native X11 workstation, where actual title, executable evidence, focus, capture,
and input still need confirmation. [Steam game listing](https://store.steampowered.com/app/2551110/Combat_Mission_Fortress_Italy/) · [Steam Deck review criteria](https://partner.steamgames.com/doc/steamhardware/compat?l=english) · [Mirrored compatibility metadata](https://steamdb.info/app/2551110/config/) · [Valve Proton](https://github.com/ValveSoftware/Proton)

Local installation metadata showed Steam build 20982441 and an existing compatibility prefix
version of `11.0-100`. This describes files on the workstation. The game's active runtime
selection and in-game build were not observed. The installation includes `Launcher.exe` and
`CM Fortress Italy.exe`. Commander requires evidence of the latter for attachment. Record both
Steam and in-game versions in a real verification and confirm actual camera bindings in the
game's Hotkeys view. [Publisher game page](https://www.matrixgames.com/game/combat-mission-fortress-italy) · [Publisher manual](https://ftp.matrixgames.com/pub/CombatMissionFortressItaly/CMFIGameManual.pdf)

## Related automation

CMAutoEditor contains a Fortress Italy profile and demonstrates editor entry via foreground
mouse clicks. The project is GPL-3.0 and its cautions explain that moving focus can send clicks
to another application. Commander uses an independently implemented identity and focus policy
and does not incorporate the project or its profiles. The separate MIT-licensed Combat Mission
RTS Controls project modifies the process, so Commander keeps to visible desktop interaction.
[CMAutoEditor](https://github.com/DerButschi/CMAutoEditor) · [Fortress Italy profile](https://github.com/DerButschi/CMAutoEditor/tree/master/profiles/fortress_italy) · [RTS Controls](https://github.com/Randomizer-mk1/combat-mission-rts-controls)
