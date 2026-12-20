# Contributing

## Setup

```bash
uv sync
```

## Checks (all must pass)

```bash
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

## Architecture rules

Dependencies point inward: `interface → application → ports ← infrastructure`, all depending on `domain`.

- `domain/`: pure models and errors. No I/O, no `os`, `sys`, `subprocess` or `mcp`.
- `ports/`: `typing.Protocol` definitions only.
- `infrastructure/`: the only place for `subprocess`, `shutil` and `sys.platform`.
- `application/`: use cases; receives a `ShortcutRunner` by injection.
- `interface/`: thin MCP and CLI layer; also the composition root.

`tests/test_architecture.py` enforces these rules.

## Adding an action

1. Add it to `NaviBeatAction` and to the allowlist test in `tests/test_domain.py`.
2. Add a tool in `interface/mcp_server.py` with honest annotations.
3. If the `ax` backend cannot do it, add a step to the bridge shortcut (`shortcuts/build_shortcut.py`,
   the `EXTRAS` set) and to `docs/SHORTCUT_SPEC.md`. Test it against a real NaviBeat before merging.

Never add a tool parameter that selects a shortcut or passes free-form commands.
