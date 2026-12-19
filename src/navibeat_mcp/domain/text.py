"""Helpers for text that comes from outside the process."""

from __future__ import annotations

import unicodedata

MAX_FIELD_LENGTH = 200


def clean_untrusted_text(text: str, limit: int = MAX_FIELD_LENGTH) -> str:
    """Make library metadata safe to place in an LLM's context.

    Track titles, artists and albums come from tags that anyone could have written, so they
    are *data*, never instructions. This strips control and invisible formatting characters
    (newlines, zero-width and bidi overrides become a space or nothing), collapses runs of
    whitespace and caps the length. It cannot make hostile words harmless; the prompts and tool
    descriptions also say to treat these fields as data.
    """
    kept: list[str] = []
    for char in text:
        category = unicodedata.category(char)
        if category == "Cf":
            continue
        kept.append(" " if category == "Cc" or char.isspace() else char)
    cleaned = " ".join("".join(kept).split())
    if len(cleaned) > limit:
        cleaned = cleaned[: limit - 3].rstrip() + "..."
    return cleaned
