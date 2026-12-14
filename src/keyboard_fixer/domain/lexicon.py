"""Word validity on top of a frequency source."""
from __future__ import annotations

import re
import unicodedata

from .ports import WordFrequencySource

_SPLIT = re.compile(r"[_\-\u05be]+|(?<=[a-z])(?=[A-Z])")
_INNER_OK = set("'’\"״׳")


class Lexicon:
    def __init__(self, source: WordFrequencySource, valid_threshold: float = 2.5) -> None:
        self._source = source
        self.threshold = valid_threshold

    def zipf(self, text: str, lang: str) -> float:
        """Frequency of the *rarest* alphabetic part (snake_case / camelCase are split)."""
        text = "".join(c for c in text if not unicodedata.category(c).startswith("M"))
        parts = [p for p in _SPLIT.split(text) if sum(c.isalpha() for c in p) >= 2]
        if not parts:
            return 0.0
        scores = []
        for p in parts:
            # punctuation inside a word means it is not a plain word in this language
            if any(not c.isalpha() and c not in _INNER_OK for c in p):
                return 0.0
            scores.append(self._source.zipf(p, lang))
        return min(scores)

    def is_valid(self, text: str, lang: str) -> bool:
        return self.zipf(text, lang) >= self.threshold
