"""Evidence providers: they describe a chunk, they never decide. (Strategy pattern.)"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

from .layout import is_hebrew_letter
from .models import Segment
from .tokenizer import Chunk

FINAL = set("ךםןףץ")
NON_FINAL = set("כמנפצ")
_WORD = re.compile(r"[A-Za-z\u05d0-\u05ea][A-Za-z\u05d0-\u05ea'\"״׳]*")


@dataclass(frozen=True)
class EvidenceContext:
    chunk: Chunk
    segment: Segment
    window: str          # text around the chunk
    window_offset: int   # chunk start inside `window`


class EvidenceProvider(Protocol):
    def collect(self, ctx: EvidenceContext) -> dict[str, Any]: ...


class OrthographyEvidence:
    """Hebrew spelling rules: final letters only at the end of a word, and vice versa."""

    def collect(self, ctx: EvidenceContext) -> dict[str, Any]:
        if ctx.chunk.script != "he":
            return {}
        letters = [c for c in ctx.chunk.core if is_hebrew_letter(c)]
        ok = not any(c in FINAL for c in letters[:-1]) and not (letters and letters[-1] in NON_FINAL)
        return {"hebrew_orthography_ok": ok}


class NeighborScriptEvidence:
    """How many words around the chunk are Hebrew / English (a hint, never a verdict)."""

    def collect(self, ctx: EvidenceContext) -> dict[str, Any]:
        counts = {"he": 0, "en": 0}
        c_start = ctx.window_offset
        c_end = c_start + len(ctx.chunk.text)
        for m in _WORD.finditer(ctx.window):
            if m.start() >= c_start and m.end() <= c_end:
                continue
            counts["he" if is_hebrew_letter(m.group()[0]) else "en"] += 1
        return {"neighbor_words": counts}


class GluedEvidence:
    def collect(self, ctx: EvidenceContext) -> dict[str, Any]:
        return {"glued_to_other_script": True} if ctx.chunk.glued else {}
