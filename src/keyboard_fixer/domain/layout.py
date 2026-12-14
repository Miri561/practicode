"""Keyboard layout conversion. The layout itself is data, loaded by infrastructure."""
from __future__ import annotations

from collections.abc import Iterable

from .models import Direction

HEBREW_LETTERS = frozenset(chr(c) for c in range(0x05D0, 0x05EB))


def is_hebrew_letter(ch: str) -> bool:
    return ch in HEBREW_LETTERS


def is_latin_letter(ch: str) -> bool:
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z")


class KeyboardLayout:
    """A bijection between the characters of two layouts on the same physical keys."""

    def __init__(self, name: str, pairs: Iterable[tuple[str, str]]) -> None:
        self.name = name
        self._en_to_he: dict[str, str] = {}
        self._he_to_en: dict[str, str] = {}
        for en, he in pairs:
            if en in self._en_to_he or he in self._he_to_en:
                raise ValueError(f"duplicate key in layout {name!r}: {en!r}/{he!r}")
            self._en_to_he[en] = he
            self._he_to_en[he] = en

    def convert(self, text: str, direction: Direction) -> str:
        if direction is Direction.HE_TO_EN:
            return "".join(self._he_to_en.get(ch, ch) for ch in text)
        # English -> Hebrew: Hebrew has no case, so uppercase letters fold to lowercase keys.
        return "".join(self._en_to_he.get(ch.lower() if ch.isalpha() else ch, ch) for ch in text)
