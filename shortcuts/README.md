# Signed shortcut

This folder holds the exported, signed `NaviBeat Bridge.shortcut` and its checksum once published.
You never need to trust it: [docs/SHORTCUT_SPEC.md](../docs/SHORTCUT_SPEC.md) lets you rebuild it by hand.

## Profiles

`build_shortcut.py` has two profiles:

- **`extras`** (default, the published file): 7 actions only, the ones the `ax` backend cannot do
  (`favorite`, `shuffle_library`, `play_favorites`, `automix_on`, `automix_off`, `offline_on`,
  `offline_off`). It is what `NAVIBEAT_BACKEND=hybrid` needs. It has no track reading and no
  play/pause, so NaviBeat's "Playing" / "Paused" dialog never appears.
- **`full`**: all 15 actions, for the standalone `shortcuts` backend and for benchmarking it.
  Build it yourself with `--profile full`.

## For maintainers: generate, sign and checksum

The shortcut is generated from `build_shortcut.py` so it is reproducible and reviewable:

```bash
uv run python shortcuts/build_shortcut.py --out "dist/NaviBeat Bridge.unsigned.shortcut"
# standalone shortcuts backend: add --profile full
```

Then sign it:

```bash
shortcuts sign --mode anyone \
  --input "dist/NaviBeat Bridge.unsigned.shortcut" \
  --output "shortcuts/NaviBeat Bridge.shortcut"

shasum -a 256 "shortcuts/NaviBeat Bridge.shortcut" > shortcuts/SHA256SUMS
```

## For users: verify before importing

```bash
cd shortcuts
shasum -a 256 -c SHA256SUMS
open "NaviBeat Bridge.shortcut"
```

Open the imported shortcut and read it against the spec before using it.
