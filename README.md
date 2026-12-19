# navibeat-mcp

A local [MCP](https://modelcontextprotocol.io) server for macOS that lets an AI assistant control the
[NaviBeat](https://apps.apple.com/app/navibeat) music player. It does not look at your screen or click
anything. It talks to NaviBeat through the App Intents that the app exposes to Apple Shortcuts.

```
LLM → navibeat-mcp (stdio) → /usr/bin/shortcuts → "NaviBeat Bridge" shortcut → NaviBeat
```

> **Status:** early alpha. The Python side is complete and tested; the `NaviBeat Bridge` shortcut
> has to be built once by you (see [docs/SHORTCUT_SPEC.md](docs/SHORTCUT_SPEC.md)).

## Why a bridge shortcut?

The `shortcuts` command line tool can only run *saved shortcuts*, not raw App Intents. So the server
sends a small JSON message (`{"action":"next"}`) to one router shortcut, which maps it to the right
NaviBeat intent and answers with JSON. One shortcut instead of fifteen.

## Install

1. Build or import the `NaviBeat Bridge` shortcut ([spec](docs/SHORTCUT_SPEC.md),
   [signing and checksums](shortcuts/README.md)).
2. Check your setup:

   ```bash
   uvx navibeat-mcp doctor
   ```

3. Register the server with your MCP client, for example:

   ```json
   {
     "mcpServers": {
       "navibeat": { "command": "uvx", "args": ["navibeat-mcp"] }
     }
   }
   ```

## Tools

| Tool | What it does |
|---|---|
| `get_current_track` | Title, artist and (when known) album. Read-only |
| `play_pause`, `pause`, `resume` | Playback state |
| `next_track`, `previous_track` | Skip around |
| `favorite_current_track`, `toggle_favorite` | Favorites |
| `shuffle_library`, `play_favorites` | Start playing something |
| `play_up_next` | Reserved: NaviBeat's intent needs a `trackID`, so the bundled bridge does not implement it yet and the call returns an error |
| `set_automix(mode)` | `on`, `off` or `toggle` |
| `set_offline_mode(enabled)` | Offline mode on or off |
| `health_check` | macOS + `shortcuts` + bridge shortcut diagnostics. Read-only |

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
| `NAVIBEAT_SHORTCUT_NAME` | `NaviBeat Bridge` | Name of the router shortcut. Validated against `^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$` |
| `NAVIBEAT_TIMEOUT_SECONDS` | `10` | Per-call timeout, clamped to 1–30 |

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
