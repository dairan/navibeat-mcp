# Signed shortcut

This folder holds the exported, signed `NaviBeat Bridge.shortcut` and its checksum once published.
You never need to trust it: [docs/SHORTCUT_SPEC.md](../docs/SHORTCUT_SPEC.md) lets you rebuild it by hand.

## For maintainers: generate, sign and checksum

The shortcut is generated from `build_shortcut.py` so it is reproducible and reviewable:

```bash
uv run python shortcuts/build_shortcut.py --out "dist/NaviBeat Bridge.unsigned.shortcut"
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
