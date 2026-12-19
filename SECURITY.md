# Security

## What this server can do

`navibeat-mcp` runs one local program, `/usr/bin/shortcuts`, to run one shortcut you installed, with one
of 16 fixed action names as input. It has no network access and reads no files.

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

## Out of scope

A malicious *shortcut* can do anything Shortcuts can do. Only install the bridge from a source you trust,
or build it yourself.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting (Security tab → Report a vulnerability) rather than a
public issue.
