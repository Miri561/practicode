"""Splits text into candidate 'chunks': single-script runs of a whitespace-delimited token."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass

from .layout import is_hebrew_letter, is_latin_letter

# Punctuation that may wrap a word. Includes keys that are letters on the other layout
# (, . ; ') because the converter handles those explicitly via candidate variants.
EDGE_CHARS = frozenset(
    "\"'()[]{}<>.,;:!?…«»“”„‘’/\\|*+=~`\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u05f3\u05f4"
)
HYPHENS = frozenset("-\u05be\u2013\u2014")  # - maqaf en-dash em-dash
_WS = re.compile(r"\S+")


@dataclass(frozen=True)
class Chunk:
    start: int
    end: int
    text: str
    core: str            # text without wrapping punctuation / niqqud
    script: str          # "he" or "en"
    glued: bool = False  # was cut from a token that mixed both scripts


def script_of(ch: str) -> str | None:
    if is_hebrew_letter(ch):
        return "he"
    if is_latin_letter(ch):
        return "en"
    return None


def strip_edges(text: str) -> str:
    start, end = 0, len(text)
    while start < end and text[start] in EDGE_CHARS:
        start += 1
    while end > start and text[end - 1] in EDGE_CHARS:
        end -= 1
    core = text[start:end]
    return "".join(c for c in core if not unicodedata.category(c).startswith("M"))  # niqqud


def iter_chunks(text: str) -> Iterator[Chunk]:
    for m in _WS.finditer(text):
        yield from _split_token(m.group(), m.start())


def _split_token(token: str, base: int) -> Iterator[Chunk]:
    pieces: list[tuple[int, int, bool]] = []
    cur, last, glued = 0, None, False
    for i, ch in enumerate(token):
        if ch in HYPHENS:
            if i > cur:
                pieces.append((cur, i, glued))
            cur, last, glued = i + 1, None, False
            continue
        s = script_of(ch)
        if s and last and s != last:
            pieces.append((cur, i, glued))
            cur, glued = i, True
        if s:
            last = s
    if cur < len(token):
        pieces.append((cur, len(token), glued))

    for a, b, g in pieces:
        piece = token[a:b]
        core = strip_edges(piece)
        scripts = {s for s in map(script_of, core) if s}
        if len(scripts) != 1:
            continue
        yield Chunk(base + a, base + b, piece, core, scripts.pop(), g or len(pieces) > 1)
