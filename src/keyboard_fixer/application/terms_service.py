from __future__ import annotations

from ..domain.errors import KeyboardFixerError
from ..domain.ports import ProtectedTerms


class TermsService:
    def __init__(self, terms: ProtectedTerms) -> None:
        self._terms = terms

    def remember(self, word: str) -> dict:
        word = word.strip()
        if not word or len(word) > 100 or any(ch.isspace() for ch in word):
            raise KeyboardFixerError("INVALID_TERM", "Provide a single word (max 100 chars).",
                                     "Use one word per call.")
        self._terms.add(word)
        return {"protected": word, "note": "Future scans will skip this word."}
