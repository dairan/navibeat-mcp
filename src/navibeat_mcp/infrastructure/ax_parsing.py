"""Pure logic for reading NaviBeat through Accessibility. No macOS calls live here.

Everything works on plain snapshots (``AXNode``, ``MenuEntry``), so it runs and is tested
on any platform. The macOS adapter only fetches the snapshots.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from navibeat_mcp.domain.errors import PlayerLayoutError
from navibeat_mcp.domain.models import NaviBeatAction

ROLE_TEXT = "AXStaticText"
ROLE_BUTTON = "AXButton"
SEPARATOR = "·"

# Prefixes macOS apps put on a button's help text ("Show Madonna").
_HELP_PREFIXES = ("mostrar ", "show ", "view ")
_AUTOMIX_HELP = re.compile(r"automix\s*[·-]\s*([^:]{1,40}):", re.IGNORECASE)

# SF Symbol names exposed as AXIdentifier by the play/pause button. Language independent.
ICON_PLAYING = "pause.fill"
ICON_PAUSED = "play.fill"

CONTROLS_MENUS = frozenset({"controles", "controls"})


def normalize(text: str) -> str:
    """Lower-case, strip accents and collapse spaces, for language-tolerant matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.casefold().split())


@dataclass(frozen=True, slots=True)
class AXNode:
    """The few attributes of an accessibility element this project reads."""

    role: str
    title: str = ""
    value: str = ""
    help: str = ""
    identifier: str = ""


@dataclass(frozen=True, slots=True)
class PlayerBar:
    """What the bottom player bar shows."""

    title: str
    artist: str
    album: str | None
    audio_format: str | None
    automix_source: str | None
    playing: bool | None


@dataclass(frozen=True, slots=True)
class MenuEntry:
    """One item of the menu bar, with an opaque handle the adapter can press."""

    menu: str
    title: str
    enabled: bool
    ref: object


def _button_text(node: AXNode) -> str:
    for candidate in (node.title, node.value):
        if candidate.strip():
            return candidate.strip()
    help_text = node.help.strip()
    lowered = help_text.casefold()
    for prefix in _HELP_PREFIXES:
        if lowered.startswith(prefix):
            return help_text[len(prefix) :].strip()
    return help_text


def play_state(nodes: Sequence[AXNode]) -> bool | None:
    """True when playing, False when paused, None when the play/pause icon is not found."""
    for node in nodes:
        if node.role == ROLE_BUTTON and node.identifier == ICON_PLAYING:
            return True
        if node.role == ROLE_BUTTON and node.identifier == ICON_PAUSED:
            return False
    return None


def _automix_source(nodes: Sequence[AXNode]) -> str | None:
    for node in nodes:
        found = _AUTOMIX_HELP.search(node.help)
        if found:
            return found.group(1).strip() or None
    return None


def parse_player_bar(nodes: Sequence[AXNode]) -> PlayerBar:
    """Read the track from the player bar's direct children.

    The bar reads ``[title, artist, "·", album, format]`` in every language, so the "·"
    separator is the anchor; the title is text and artist/album are buttons.
    """
    anchor = next(
        (
            index
            for index, node in enumerate(nodes)
            if node.role == ROLE_TEXT and node.value.strip() == SEPARATOR
        ),
        None,
    )
    if anchor is None or anchor < 2 or anchor + 1 >= len(nodes):
        raise PlayerLayoutError("the title/artist/album row was not found")
    title_node, artist_node, album_node = nodes[anchor - 2], nodes[anchor - 1], nodes[anchor + 1]
    title = title_node.value.strip() or title_node.title.strip()
    if title_node.role != ROLE_TEXT or not title:
        raise PlayerLayoutError("the track title was not found")
    format_node = nodes[anchor + 2] if anchor + 2 < len(nodes) else None
    audio_format = (
        format_node.value.strip() if format_node and format_node.role == ROLE_TEXT else ""
    )
    return PlayerBar(
        title=title,
        artist=_button_text(artist_node),
        album=_button_text(album_node) or None,
        audio_format=audio_format or None,
        automix_source=_automix_source(nodes),
        playing=play_state(nodes),
    )


# Exact (normalized) item titles per action, Portuguese and English.
_EXACT: Mapping[NaviBeatAction, tuple[str, ...]] = {
    NaviBeatAction.PLAY_PAUSE: ("tocar / pausar", "play / pause", "play or pause", "play/pause"),
    NaviBeatAction.NEXT: ("proxima", "next", "next track"),
    NaviBeatAction.PREVIOUS: ("anterior", "previous", "previous track"),
    NaviBeatAction.STOP: ("parar", "stop"),
    NaviBeatAction.VOLUME_UP: ("aumentar volume", "increase volume", "volume up"),
    NaviBeatAction.VOLUME_DOWN: ("diminuir volume", "decrease volume", "volume down"),
    NaviBeatAction.SEEK_FORWARD_10S: (
        "avancar 10 segundos",
        "skip forward 10 seconds",
        "seek forward",
    ),
    NaviBeatAction.SEEK_BACKWARD_10S: (
        "voltar 10 segundos",
        "skip backward 10 seconds",
        "seek backward",
    ),
    NaviBeatAction.TOGGLE_SHUFFLE: ("alternar aleatorio", "toggle shuffle", "shuffle"),
    NaviBeatAction.TOGGLE_FAVORITE: ("favoritar", "favorite"),
    NaviBeatAction.TOGGLE_REPEAT: (
        "alternar modo de repeticao",
        "toggle repeat",
        "repeat",
    ),
}
# The AutoMix item's title carries the source ("Alternar AutoMix · ListenBrainz"), so it is
# matched by prefix. "Fonte do AutoMix" (a different item) must not match.
_PREFIX: Mapping[NaviBeatAction, tuple[str, ...]] = {
    NaviBeatAction.TOGGLE_AUTOMIX: ("alternar automix", "toggle automix"),
}

MENU_ACTIONS: frozenset[NaviBeatAction] = frozenset(_EXACT) | frozenset(_PREFIX)


def resolve_menu_item(action: NaviBeatAction, entries: Sequence[MenuEntry]) -> MenuEntry | None:
    """Find the Controls menu item for ``action``, or None. Only allowlisted titles match."""
    exact = _EXACT.get(action, ())
    prefixes = _PREFIX.get(action, ())
    for entry in entries:
        if normalize(entry.menu) not in CONTROLS_MENUS:
            continue
        title = normalize(entry.title)
        if title in exact or any(title.startswith(prefix) for prefix in prefixes):
            return entry
    return None
