from __future__ import annotations

import pytest

from navibeat_mcp.domain.errors import PlayerLayoutError
from navibeat_mcp.domain.models import NaviBeatAction
from navibeat_mcp.infrastructure.ax_parsing import (
    MENU_ACTIONS,
    AXNode,
    MenuEntry,
    normalize,
    parse_player_bar,
    play_state,
    resolve_menu_item,
)


def bar(*, playing_icon: str = "pause.fill", lang: str = "pt") -> list[AXNode]:
    show = "Mostrar " if lang == "pt" else "Show "
    return [
        AXNode("AXButton", help="Faixa Anterior"),
        AXNode("AXButton", identifier=playing_icon),
        AXNode(
            "AXButton",
            help="AutoMix · Last.fm: continuar tocando faixas semelhantes (com tecnologia do La...",
        ),
        AXNode("AXStaticText", value="Like a Prayer"),
        AXNode("AXButton", help=f"{show}Madonna"),
        AXNode("AXStaticText", value="·"),
        AXNode("AXButton", help=f"{show}[standalone recordings]"),
        AXNode("AXStaticText", value="MP3 · 320 kbps"),
        AXNode("AXMenuButton", title="Mais ações", help="Mais"),
    ]


def test_parse_player_bar_reads_every_field() -> None:
    parsed = parse_player_bar(bar())
    assert parsed.title == "Like a Prayer"
    assert parsed.artist == "Madonna"
    assert parsed.album == "[standalone recordings]"
    assert parsed.audio_format == "MP3 · 320 kbps"
    assert parsed.automix_source == "Last.fm"
    assert parsed.playing is True


def test_parse_player_bar_is_language_independent() -> None:
    assert parse_player_bar(bar(lang="en")).artist == "Madonna"


def test_artist_prefers_title_then_value_over_help() -> None:
    nodes = bar()
    nodes[4] = AXNode("AXButton", title="Madonna", help="Mostrar outra coisa")
    assert parse_player_bar(nodes).artist == "Madonna"


def test_missing_optional_fields_become_none() -> None:
    nodes = [
        AXNode("AXStaticText", value="Song"),
        AXNode("AXButton", help="Mostrar Artist"),
        AXNode("AXStaticText", value="·"),
        AXNode("AXButton"),
    ]
    parsed = parse_player_bar(nodes)
    assert (parsed.album, parsed.audio_format, parsed.automix_source, parsed.playing) == (
        None,
        None,
        None,
        None,
    )


@pytest.mark.parametrize(
    "nodes",
    [
        [],
        [AXNode("AXStaticText", value="only title")],
        [AXNode("AXButton"), AXNode("AXStaticText", value="·"), AXNode("AXButton")],
        [AXNode("AXButton"), AXNode("AXButton"), AXNode("AXStaticText", value="·")],
        [
            AXNode("AXButton", help="x"),
            AXNode("AXButton"),
            AXNode("AXStaticText", value="·"),
            AXNode("AXButton"),
        ],
    ],
)
def test_unrecognised_layout_raises(nodes: list[AXNode]) -> None:
    with pytest.raises(PlayerLayoutError):
        parse_player_bar(nodes)


def test_play_state_from_icon() -> None:
    assert play_state(bar(playing_icon="pause.fill")) is True
    assert play_state(bar(playing_icon="play.fill")) is False
    assert play_state([AXNode("AXButton", identifier="other")]) is None


def test_normalize_strips_accents_case_and_spaces() -> None:
    assert normalize("  Próxima  ") == "proxima"
    assert normalize("Avançar 10 Segundos") == "avancar 10 segundos"


def entries(*titles: str, menu: str = "Controles", enabled: bool = True) -> list[MenuEntry]:
    return [MenuEntry(menu, title, enabled, object()) for title in titles]


PT = (
    "Tocar / Pausar",
    "Próxima",
    "Anterior",
    "Parar",
    "Aumentar volume",
    "Diminuir volume",
    "Avançar 10 segundos",
    "Voltar 10 segundos",
    "Alternar Aleatório",
    "Favoritar",
    "Avaliar",
    "Alternar Modo de Repetição",
    "Alternar AutoMix · ListenBrainz",
    "Fonte do AutoMix",
)


@pytest.mark.parametrize(
    ("action", "title"),
    [
        (NaviBeatAction.PLAY_PAUSE, "Tocar / Pausar"),
        (NaviBeatAction.NEXT, "Próxima"),
        (NaviBeatAction.PREVIOUS, "Anterior"),
        (NaviBeatAction.STOP, "Parar"),
        (NaviBeatAction.VOLUME_UP, "Aumentar volume"),
        (NaviBeatAction.VOLUME_DOWN, "Diminuir volume"),
        (NaviBeatAction.SEEK_FORWARD_10S, "Avançar 10 segundos"),
        (NaviBeatAction.SEEK_BACKWARD_10S, "Voltar 10 segundos"),
        (NaviBeatAction.TOGGLE_SHUFFLE, "Alternar Aleatório"),
        (NaviBeatAction.TOGGLE_FAVORITE, "Favoritar"),
        (NaviBeatAction.TOGGLE_REPEAT, "Alternar Modo de Repetição"),
        (NaviBeatAction.TOGGLE_AUTOMIX, "Alternar AutoMix · ListenBrainz"),
    ],
)
def test_portuguese_menu_resolves_every_action(action: NaviBeatAction, title: str) -> None:
    found = resolve_menu_item(action, entries(*PT))
    assert found is not None
    assert found.title == title


def test_english_menu_resolves() -> None:
    en = entries("Play / Pause", "Next Track", "Toggle AutoMix · Last.fm", menu="Controls")
    assert resolve_menu_item(NaviBeatAction.NEXT, en) is not None
    assert resolve_menu_item(NaviBeatAction.PLAY_PAUSE, en) is not None
    assert resolve_menu_item(NaviBeatAction.TOGGLE_AUTOMIX, en) is not None


def test_automix_never_matches_the_source_picker() -> None:
    only_source = entries("Fonte do AutoMix")
    assert resolve_menu_item(NaviBeatAction.TOGGLE_AUTOMIX, only_source) is None


def test_only_the_controls_menu_is_searched() -> None:
    elsewhere = entries("Próxima", menu="Ir")
    assert resolve_menu_item(NaviBeatAction.NEXT, elsewhere) is None


def test_actions_without_a_menu_item_are_not_menu_actions() -> None:
    for action in (
        NaviBeatAction.PAUSE,
        NaviBeatAction.OFFLINE_ON,
        NaviBeatAction.SHUFFLE_LIBRARY,
        NaviBeatAction.AUTOMIX_ON,
    ):
        assert action not in MENU_ACTIONS
        assert resolve_menu_item(action, entries(*PT)) is None
