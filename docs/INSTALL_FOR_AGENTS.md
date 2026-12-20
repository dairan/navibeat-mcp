# Installing navibeat-mcp (for AI assistants)

Follow these steps in order. Stop and ask the user whenever a step says **user**: macOS only lets
the person grant permissions, and you must not try to bypass them.

## 1. Check the machine

- macOS only. Run `uname` and stop if it is not `Darwin`.
- NaviBeat must be installed: `ls /Applications/NaviBeat.app`.
- `uv` must be installed: `uv --version`. If it is missing, ask the user before installing it.

## 2. See what is missing

```bash
uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp setup
```

It prints a numbered "To do" list and the exact command to register the server. It changes nothing.

## 3. Do what the list says

- **Accessibility permission (user).** The user grants it, in System Settings > Privacy & Security >
  Accessibility (some macOS versions call it "Device Control & Data Access"), to the app that
  launches the server, then **restarts that app**. Read [SECURITY.md](../SECURITY.md) to the user
  first: the permission covers everything that app launches.
- **Open NaviBeat** and start a track if the list says the player bar is not readable.
- **Optional shortcut (user).** It adds favorite, shuffle library, play favorites, AutoMix on/off
  and offline mode. Verify and open it:

  ```bash
  cd shortcuts && shasum -a 256 -c SHA256SUMS && open "NaviBeat Bridge.shortcut"
  ```

  The user clicks **Add** in the Shortcuts window. If a second copy named "NaviBeat Bridge 2"
  appears, ask the user to delete the old one. Skip this step if they do not want the extras.

## 4. Register the server

Use the command from step 2. For Claude Code:

```bash
claude mcp add navibeat -e NAVIBEAT_TIMEOUT_SECONDS=30 -- uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp
```

Other clients: add the JSON block `setup` printed to their MCP config file. Do not set
`NAVIBEAT_BACKEND` unless the user asks: the default `auto` picks the right backend.

## 5. Verify

Run `uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp doctor` (every line must say `[ok]`), then open a **new** client session,
because tools load when it starts, and call `health_check`, then `get_current_track`.

Do not run actions that change playback (`stop_playback`, `shuffle_library`, `play_favorites`)
as a test: `stop_playback` discards the player's queue. `pause` then `resume` is a safe check.
