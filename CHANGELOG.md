# Changelog

All notable changes. The format follows [Keep a Changelog](https://keepachangelog.com/).

## [0.2.2]

### Removed
- The PyPI release workflow: the project is not published there, and a workflow that can only
  fail does not belong on a Release. It can come back when there is a PyPI trusted publisher.

## [0.2.1]

### Changed
- Not published to PyPI (it is a proof of concept): every install command now uses
  `uvx --from git+https://github.com/dairan/navibeat-mcp@<tag> navibeat-mcp`.

## [0.2.0]

### Added
- Accessibility (`ax`) backend: reads the player bar and presses NaviBeat's menu items. About 40
  times faster than Shortcuts on reads, with no popups and no focus changes.
- `hybrid` backend: `ax` plus a small shortcut for the actions the menu cannot do (favorite,
  shuffle library, play favorites, AutoMix on/off, offline mode).
- `NAVIBEAT_BACKEND=auto` (the new default): `hybrid` when the `NaviBeat Bridge` shortcut is
  installed, `ax` otherwise.
- Tools only for what the active backend supports; new tools `stop_playback`, `volume_up`,
  `volume_down`, `seek_forward_10s`, `seek_backward_10s`, `toggle_shuffle`, `toggle_repeat`.
- `navibeat-mcp benchmark`: latency of each backend (read-only by default).
- `navibeat-mcp audit <app>`: read-only report of how any installed macOS app can be controlled
  (scripting dictionary, App Intents, URL scheme, Accessibility).
- `navibeat-mcp setup`: what is missing and how to register the server.
- `docs/INSTALL_FOR_AGENTS.md`: install path for AI assistants.

### Changed
- The published shortcut now has only the 7 extra actions. The full 15-action shortcut can still be
  built with `build_shortcut.py --profile full` for the standalone `shortcuts` backend.
- `mcp>=2.0` (`MCPServer`) instead of FastMCP.

### Known limitations
- Shortcut actions are slow (3 to 12 s) and cannot be confirmed through Accessibility: NaviBeat
  shows a short message that must fade before the shortcut finishes. Use `NAVIBEAT_TIMEOUT_SECONDS`
  of 20 to 30 with `hybrid`.
- `stop_playback` removes NaviBeat's player bar and discards the queue.
- Volume and seek are accepted but their effect cannot be read back.
- `play_up_next` is reserved: NaviBeat's intent needs a track ID.

## [0.1.0]

First version: MCP server over stdio with the Shortcuts backend and the signed
`NaviBeat Bridge` shortcut.
