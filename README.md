# navibeat-mcp

A local [MCP](https://modelcontextprotocol.io) server for macOS that lets an AI assistant read and
control the [NaviBeat](https://apps.apple.com/app/navibeat) music player. It has two backends you
can use alone, plus `hybrid`, which combines them:

| | `ax` | `shortcuts` |
|---|---|---|
| How | macOS Accessibility API: reads NaviBeat's player bar and presses its menu items | Apple Shortcuts runs a `NaviBeat Bridge` shortcut that calls NaviBeat's App Intents |
| Setup | One macOS permission (Accessibility) | Import one shortcut |
| Speed (measured) | ~8 ms per read | ~340 ms per call |
| Reads | title, artist, album, audio format, AutoMix source | title, artist, album |
| Extra actions | stop, volume, seek ±10 s, shuffle and repeat toggles | offline mode, shuffle library, play favorites, explicit AutoMix on/off |
| Stability | Depends on NaviBeat's on-screen layout and menu names | Depends on NaviBeat's published App Intents |
| Mouse or focus | Never moves the mouse or takes focus (it presses menu items) | None |

```
LLM → navibeat-mcp (stdio) → backend → NaviBeat
                              ├─ ax:        Accessibility API (AXUIElement)
                              └─ shortcuts: /usr/bin/shortcuts → "NaviBeat Bridge" shortcut
```

**`hybrid`** is `ax` plus a small shortcut that only covers what the menu cannot do: mark a track
as favorite, shuffle the library, play favorites, explicit AutoMix on/off and offline mode. Reads
and playback controls go through `ax`, so the shortcut's "Playing" / "Paused" dialog never gets in
the way. It is the setup to use if you want those extra actions.

The extra actions are slow and cannot be confirmed through Accessibility: NaviBeat shows a short
message ("AutoMix on", ...) that fades by itself, and the shortcut only finishes when it is gone.
Measured: 3 to 10+ seconds per call, and one call exceeded the default 10 s timeout even though the
action had been applied. With `hybrid`, set `NAVIBEAT_TIMEOUT_SECONDS` to 20-30, and check the
result in the app.

> **Not on PyPI.** This is a proof of concept, so every command below installs straight from
> GitHub, pinned to a release tag. Install [uv](https://docs.astral.sh/uv/) first.

> **Status:** early alpha (see the [changelog](CHANGELOG.md)). Every action was exercised against a
> real NaviBeat; see
> [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the layers.

## Install

0. Let an AI do it: point your assistant at [docs/INSTALL_FOR_AGENTS.md](docs/INSTALL_FOR_AGENTS.md),
   or run `uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp setup` to see what is missing and how to register the server.
1. Backend: `NAVIBEAT_BACKEND` defaults to **`auto`**: `ax`, plus the small shortcut's extra
   actions when `NaviBeat Bridge` is installed (that is `hybrid`). Force one with `ax`,
   `shortcuts` or `hybrid`.
   - **`ax`:** grant Accessibility to the app that launches the server (your MCP client or terminal)
     in System Settings → Privacy & Security, then **restart that app**: macOS only applies the
     permission to processes started afterwards. On some macOS versions this pane is listed as
     "Device Control & Data Access". The permission covers everything that app launches: read
     [SECURITY.md](SECURITY.md) first.
   - **`shortcuts` and `hybrid`:** import the `NaviBeat Bridge` shortcut ([spec](docs/SHORTCUT_SPEC.md),
     [signing and checksums](shortcuts/README.md)). The published one is the small "extras"
     profile (7 actions) that `hybrid` needs; the standalone `shortcuts` backend needs the "full"
     profile, which you build yourself (see `shortcuts/README.md`). Known limitation: NaviBeat's play/pause
     intents answer with a "Playing" / "Paused" dialog that waits for an OK click, and turning off
     "Show When Run" does not hide it. Until it is dismissed, the call times out. That is why
     the published shortcut has no play/pause: `ax` does those.
2. Check your setup:

   ```bash
   uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp doctor
   ```

3. Register the server with your MCP client, for example:

   ```json
   {
     "mcpServers": {
       "navibeat": {
         "command": "uvx",
         "args": ["--from", "git+https://github.com/dairan/navibeat-mcp@v0.2.1", "navibeat-mcp"],
         "env": { "NAVIBEAT_TIMEOUT_SECONDS": "30" }
       }
     }
   }
   ```

To switch backends, change `NAVIBEAT_BACKEND` and restart the client.

## Tools

Only the tools the active backend supports are registered, so the model is never offered an action
that would always fail. `health_check` lists them under `supported_actions`.

`hybrid` offers every tool in the `ax` column plus these `shortcuts`-only ones: `favorite_current_track`, `shuffle_library`, `play_favorites`, `set_automix` with `on` / `off`, and `set_offline_mode`.

| Tool | `ax` | `shortcuts` |
|---|---|---|
| `get_current_track` (read-only; the `ax` backend also returns `audio_format` and `automix_source`) | yes | yes |
| `play_pause`, `next_track`, `previous_track` | yes | yes |
| `pause`, `resume` (idempotent: they check the play/pause icon first on `ax`) | yes | yes |
| `stop_playback`, `volume_up`, `volume_down`, `seek_forward_10s`, `seek_backward_10s` | yes | no |
| `toggle_shuffle`, `toggle_repeat` | yes (each press advances a cycle of three states: shuffle is off / on / smart, repeat is off / all / one) | no |
| `toggle_favorite` | yes (menu item "Favoritar"; verified live to be a pure toggle) | yes |
| `favorite_current_track`, `shuffle_library`, `play_favorites` | no | yes |
| `play_up_next` | no | reserved: NaviBeat's intent needs a `trackID`, so the bundled bridge returns an error |
| `set_automix(mode)` | `toggle` only | `on`, `off`, `toggle` |
| `set_offline_mode(enabled)` | no | yes |
| `health_check` (read-only) | yes | yes |

Verified live on the `ax` backend (hybrid for the extras): every tool above except `play_up_next`.
Notes from those runs: `stop_playback` removes NaviBeat's player bar, so reads fail with a
"no track may be loaded" error until something plays again; `favorite_current_track` is idempotent
(on an already favorite track nothing changes); volume and seek are accepted but their effect
cannot be read back through Accessibility.

## Audit any app

`audit` answers "how can I control this app?" for any installed macOS app, without touching it:

```bash
uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp audit Notes
uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp audit /Applications/Figma.app --json
```

It checks four layers, from most to least semantic, and recommends the first available one:
AppleScript dictionary (`sdef`), App Intents published to Shortcuts, URL scheme, and Accessibility
(menus and windows; the app must be running and your terminal needs the Accessibility permission).
It only reads bundle metadata and the accessibility tree: it never launches, clicks or scripts the app.

## Benchmark

Compare the two backends on your own machine (read-only by default):

```bash
uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp benchmark                  # both backends, 20 iterations, Markdown
uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp benchmark --backend ax -n 50 --json
uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp benchmark --include-mutating
```

It reports successes, the first ("cold") call, min, p50, p95 and max in milliseconds, and which
track fields each backend returns. A backend that fails its health check is listed as skipped.
`--include-mutating` also presses play/pause twice per iteration (a brief audio blip, state
restored). Numbers depend on your Mac and on NaviBeat's window.

## Resources and prompts

| Kind | Name | What it is |
|---|---|---|
| Resource | `navibeat://now-playing` | The current track as JSON (read-only) |
| Prompt | `whats_playing` | Asks the model to look up the current track and tell you about it (`language`: `en` or `pt-BR`) |

Track titles, artists and albums come from library tags, which anyone could have written. The server strips
control and invisible characters and caps their length, and the prompt tells the model to treat them as data.

No tool accepts a shortcut name or a raw command. The model chooses among these fixed actions and nothing else.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `NAVIBEAT_BACKEND` | `auto` | `auto`, `ax`, `shortcuts` or `hybrid`. Anything else makes the server refuse to start |
| `NAVIBEAT_SHORTCUT_NAME` | `NaviBeat Bridge` | Name of the router shortcut (`shortcuts` backend only). Validated against `^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$` |
| `NAVIBEAT_TIMEOUT_SECONDS` | `10` | Per-call timeout for `shortcuts`, between 1 and 30 |

## Security

See [SECURITY.md](SECURITY.md). In short: no shell, closed action allowlist, strict config validation,
timeouts, 64 KB output cap, logs only on stderr, sanitized errors.

## Development

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run pyright
uv run pytest
```

The test suite never needs macOS or NaviBeat. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
