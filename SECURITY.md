# Security

## What this server can do

`navibeat-mcp` has two backends, and `hybrid`/`auto` combine them. It has no network access and the
server reads no files. The `audit` command (CLI only, never an MCP tool) reads an app's bundle
metadata and, if you grant it, its accessibility tree; it never launches, clicks or scripts the app.
`setup` and `doctor` only print.

- **`shortcuts`:** runs one local program, `/usr/bin/shortcuts`, to run one shortcut you installed, with
  one of a fixed set of action names as input.
- **`ax`:** reads NaviBeat's window and presses items of its **Controls** menu through the macOS
  Accessibility API. It never sends mouse or keyboard events, so it cannot click or type anywhere else.

## Threat model

The MCP client (an LLM) is **untrusted input**. The shortcut file and the local environment are trusted.

| Threat | Mitigation |
|---|---|
| The model runs arbitrary shortcuts or commands | No tool takes a shortcut name or command. The shortcut name comes only from local configuration |
| Shell injection | Subprocesses use an argument list; `shell=True` never appears (enforced by a test) |
| Option injection through the shortcut name | Name must match `^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$`, so it cannot start with `-` or contain separators or control characters |
| Action smuggling | `NaviBeatAction` is a closed `StrEnum`; unknown values are rejected before anything runs |
| Hung or runaway process | Timeout (1–30 s), process group kill, 64 KB cap on stdout and stderr |
| Protocol corruption | All logs go to stderr; stdout is reserved for MCP JSON-RPC |
| Information leaks to the model | Tracebacks and absolute paths never reach tool results; bridge messages are sanitized and truncated |
| A tampered shortcut file | You can rebuild it by hand from [docs/SHORTCUT_SPEC.md](docs/SHORTCUT_SPEC.md) or verify `shortcuts/SHA256SUMS` |

## The Accessibility permission (`ax` backend)

macOS grants Accessibility to an *app*, not to this server. The server inherits it from the app that
launches it (your MCP client or terminal), and so does **everything else that app launches**, including
other MCP servers and any shell it starts. Accessibility lets a process read and press the interface of
**any** app, not only NaviBeat. Our code only ever talks to NaviBeat and only presses allowlisted menu
items, but the permission itself is broad: grant it only to a client you trust, or use the `shortcuts`
backend, which needs no such permission. macOS applies a new grant only to processes started afterwards,
so restart the app after granting.

| Threat | Mitigation |
|---|---|
| The model presses arbitrary buttons or menu items | No tool takes a menu title or element. Items are looked up only from a fixed table of titles per action, and only in the Controls menu |
| A track title tries to instruct the model | Titles, artists and albums are untrusted: control and invisible characters are stripped and length is capped |
| Reading too much of NaviBeat's UI | Only the menu bar and the direct children of the player group are read; lists, tables and lyrics are never entered |
| NaviBeat changes its layout | The server fails with a clear error instead of guessing; `doctor` reports what it cannot find |

## The hybrid backend

`hybrid` (and `auto`, when the shortcut is installed) adds seven shortcut actions to the `ax` tools:
favorite, shuffle library, play favorites, AutoMix on/off and offline mode. They go through the same
closed action list as every other tool. The shortcut that implements them is smaller than the full
one and can no longer read the track or control playback, so there is less in it to audit.

## Out of scope

A malicious *shortcut* can do anything Shortcuts can do. Only install the bridge from a source you trust,
or build it yourself.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting (Security tab → Report a vulnerability) rather than a
public issue.
