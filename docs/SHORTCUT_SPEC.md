# NaviBeat Bridge: shortcut specification

Build this shortcut by hand if you do not want to trust a downloaded file. It is a router: it receives
JSON text, picks the matching NaviBeat App Intent and answers with JSON.

> Intent names below are the English titles from NaviBeat's own App Intents metadata; your Shortcuts app
> may show them localized. `shortcuts/build_shortcut.py` generates exactly this shortcut, so you can also
> read that script instead of clicking it together by hand.

> The published shortcut is the **extras** profile: it implements only `favorite`, `shuffle_library`,
> `play_favorites`, `automix_on`, `automix_off`, `offline_on` and `offline_off`, which is what
> `NAVIBEAT_BACKEND=hybrid` needs. The table below is the **full** profile, used by the standalone
> `shortcuts` backend (`build_shortcut.py --profile full`).

## Name

`NaviBeat Bridge` (or any name allowed by `NAVIBEAT_SHORTCUT_NAME`).

## Settings

- Details → turn **off** "Show in Share Sheet" and "Pin in Menu Bar".
- Accept input of type **Text** only.

## Contract

Input (stdin, UTF-8 JSON):

```json
{"action": "next"}
```

Output (stdout, JSON text, one object):

```json
{"ok": true, "action": "next"}
{"ok": false, "error": "reason"}
{"ok": true, "title": "Forget You", "artist": "CeeLo Green", "album": "Lady Killer"}
```

`album` is optional. Only `get_current_track` returns track fields; commands echo `action`.

## Steps

1. **Receive** Text from Shortcut Input (stdin).
2. **Get Dictionary from** Input.
3. **Get Dictionary Value** (type *Value*) for key `action`.
4. **Get Text from Input** on that value. This step matters: without it the **If** blocks cannot compare
   against text and Shortcuts reports "choose a value for each parameter".
5. One **If** *Text* **is** `<action name>` block per row of the table below. Inside it run the listed
   NaviBeat action, build the output Dictionary, and **Stop and Output** it (set "If there's nowhere to output" to *Do Nothing* so no result window pops up). Leave the empty **Otherwise**.
6. After the last block: **Dictionary** `ok` = false, `error` = `unknown action` → **Stop and Output**.

| `Action` is | NaviBeat action to run |
|---|---|
| `get_current_track` | Get Current Track (special output, see below) |
| `play_pause` | Play or Pause (`TogglePlaybackIntent`) |
| `pause` | Pause |
| `resume` | Resume |
| `next` | Next Track |
| `previous` | Previous Track |
| `favorite` | Favorite Current Track |
| `toggle_favorite` | Toggle Favorite |
| `shuffle_library` | Shuffle Library |
| `play_favorites` | Play Favorites |
| `play_next_track` | *Not implemented:* NaviBeat's `Play Up Next Track` requires a `trackID`, so it cannot be zero-config |
| `automix_on` | Enable AutoMix |
| `automix_off` | Disable AutoMix |
| `toggle_automix` | Toggle AutoMix |
| `offline_on` | Set Offline Mode → on |
| `offline_off` | Set Offline Mode → off |

### Output for commands

**Dictionary** with `ok` = `true` (Boolean) and `action` = `Action` (Text) → **Stop and Output** it (set "If there's nowhere to output" to *Do Nothing* so no result window pops up).

### Output for `get_current_track`

1. Run **Get Current Track**.
2. **Dictionary** with `ok` = `true` (Boolean), `title` = the track's Title, `artist` = its Artist, and
   optionally `album` = its Album.
3. **Stop and Output** the Dictionary.

## Gotchas

- `shortcuts run` hides stdout when attached to a terminal. Pipe it to see the output:
  `echo '{"action":"get_current_track"}' | shortcuts run "NaviBeat Bridge" -i - | cat`.
- The last executed step must be **Stop and Output** (or the final output step), or stdout is empty.
- Do not add steps that open apps, show dialogs or ask for input: the call would hang until the timeout.

## Verify

```bash
echo '{"action":"get_current_track"}' | shortcuts run "NaviBeat Bridge" -i - | cat
uvx --from git+https://github.com/dairan/navibeat-mcp@v0.2.1 navibeat-mcp doctor
```
