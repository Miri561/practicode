"""User-maintained list of words the scanner must never touch (names, jargon)."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


class JsonProtectedTerms:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._terms: set[str] = set()
        if path.exists():
            try:
                self._terms = set(json.loads(path.read_text(encoding="utf-8")).get("terms", []))
            except (OSError, ValueError):
                self._terms = set()

    @staticmethod
    def _norm(word: str) -> str:
        return word.strip().casefold()

    def is_protected(self, word: str) -> bool:
        return self._norm(word) in self._terms

    def add(self, word: str) -> None:
        self._terms.add(self._norm(word))
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self._path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"terms": sorted(self._terms)}, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self._path)
