# Architecture

Ports and adapters. Dependencies point inward; `tests/test_architecture.py` enforces it.

```
interface/        mcp_server.py  cli.py  config.py     MCP tools, CLI, environment
                  benchmark_report  audit_report       Markdown and JSON renderers
                  setup_guide                          text for `setup`
application/      service.py  benchmark.py  audit.py   use cases, capability checks, sanitizing
ports/            backend.py  runner.py  inspector.py  Protocols
domain/           models  errors  text  audit          immutable types, no I/O
infrastructure/   macos_ax  pyobjc_ax  ax_parsing      Accessibility backend
                  shortcuts_backend  macos_shortcuts   Shortcuts backend
                  composite_backend                    hybrid: primary backend plus borrowed actions
                  macos_inspector                      audit: bundle metadata, sdef, Accessibility probe
                  factory                              picks the backend (auto: hybrid if the shortcut exists)
```

## One port, two backends, one composite

`NaviBeatBackend` has `name`, `capabilities`, `health_checks()`, `get_current_track()` and
`execute_action()`. The service refuses any action outside `capabilities` before the backend is called,
and the MCP layer registers only the tools the backend supports. `CompositeBackend` (`hybrid`) wraps
two backends: the primary one reads and handles everything it supports, and the second one is
asked only for actions the primary cannot do. It needs no change in the layers above.

## Why AX is split in three

| Module | Role | Tested on Linux |
|---|---|---|
| `ax_parsing.py` | Pure functions: `parse_player_bar`, `resolve_menu_item`, `play_state`. Work on plain snapshots | yes |
| `macos_ax.py` | Backend logic over an `AXApi` Protocol (permission, app, window, menu, press) | yes, with `FakeAXApi` |
| `pyobjc_ax.py` | The only file that imports PyObjC, lazily | no (needs macOS) |

## AX vs Shortcuts

- AX reads in a few milliseconds and adds volume, seek, stop and repeat, but depends on NaviBeat's
  layout and menu names, and needs a broad macOS permission.
- Shortcuts goes through NaviBeat's published App Intents and needs no permission, but is slower and needs
  a shortcut imported once.
- Reading play/pause state on AX uses the button's `AXIdentifier` (an SF Symbol name: `pause.fill` while
  playing, `play.fill` while paused), which does not change with the system language.
