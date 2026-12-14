"""Finds suspicious chunks and gathers evidence. Deterministic; the *model* decides."""
from __future__ import annotations

import dataclasses
import re
from collections import Counter
from collections.abc import Sequence

from .evidence import EvidenceContext, EvidenceProvider
from .layout import KeyboardLayout
from .lexicon import Lexicon
from .models import Candidate, Classification, Direction, Segment, Suspect
from .ports import ProtectedTerms
from .tokenizer import Chunk, iter_chunks, strip_edges

CODE_KINDS = frozenset({"identifier", "code", "keyword"})
_NON_WORD = re.compile(r"https?://|www\.|@|\\|[A-Za-z]:[/\\]|\d")


class Scanner:
    def __init__(
        self,
        layout: KeyboardLayout,
        lexicon: Lexicon,
        protected: ProtectedTerms,
        providers: Sequence[EvidenceProvider],
        context_chars: int = 150,
    ) -> None:
        self._layout = layout
        self._lex = lexicon
        self._protected = protected
        self._providers = providers
        self._ctx = context_chars

    def scan(self, segments: Sequence[Segment], strict: bool = False) -> list[Suspect]:
        found: list[Suspect] = []
        occurrences: Counter[str] = Counter()
        for idx, seg in enumerate(segments):
            for chunk in iter_chunks(seg.text):
                occurrences[chunk.core.casefold()] += 1
                suspect = self._inspect(chunk, seg, idx, segments, strict)
                if suspect:
                    found.append(suspect)
        result = []
        for n, s in enumerate(found, start=1):
            ev = dict(s.evidence, occurrences_in_scan=occurrences[s.original_core().casefold()])
            result.append(dataclasses.replace(s, id=f"s{n}", evidence=ev))
        return result

    # -- internals ---------------------------------------------------------------------

    def _inspect(self, chunk: Chunk, seg: Segment, idx: int,
                 segments: Sequence[Segment], strict: bool) -> Suspect | None:
        if _NON_WORD.search(chunk.text) or sum(c.isalpha() for c in chunk.core) < 2:
            return None
        if self._protected.is_protected(chunk.core):
            return None

        direction = Direction.HE_TO_EN if chunk.script == "he" else Direction.EN_TO_HE
        orig_zipf = self._lex.zipf(chunk.core, direction.source_lang)
        orig_valid = orig_zipf >= self._lex.threshold
        candidates = self._candidates(chunk, direction)
        cand_valid = any(direction.target_lang in c.valid_in for c in candidates)

        in_code = seg.kind in CODE_KINDS
        hebrew_in_code = in_code and chunk.script == "he"
        evidence = self._evidence(chunk, seg)
        if hebrew_in_code:
            evidence["hebrew_letters_in_code"] = True

        if orig_valid and cand_valid:
            cls = Classification.BOTH_VALID
        elif cand_valid:
            cls = Classification.CONVERSION_LIKELY
        elif hebrew_in_code:
            cls = Classification.HEBREW_IN_CODE
        elif orig_valid:
            return None  # a normal word of its own language
        else:
            orthography_bad = evidence.get("hebrew_orthography_ok") is False
            if not (strict or orthography_bad):
                return None  # probably a name / term: leave alone unless strict
            cls = Classification.UNKNOWN_BOTH

        evidence.update(original_core=chunk.core, original_zipf=orig_zipf)
        return Suspect(
            id="", segment_id=seg.id, kind=seg.kind, where=seg.where,
            start=chunk.start, end=chunk.end, original=chunk.text, classification=cls,
            original_valid_in=(direction.source_lang,) if orig_valid else (),
            candidates=tuple(candidates), evidence=evidence,
            **self._context(chunk, seg, idx, segments),
        )

    def _candidates(self, chunk: Chunk, direction: Direction) -> list[Candidate]:
        target = direction.target_lang
        variants: dict[str, None] = {}
        full = self._layout.convert(chunk.text, direction)
        variants[full] = None
        # "core only": keep wrapping punctuation as typed, convert just the word
        lead = trail = ""
        at = chunk.text.find(chunk.core)
        if at >= 0:
            lead, trail = chunk.text[:at], chunk.text[at + len(chunk.core):]
        if lead or trail:
            variants[lead + self._layout.convert(chunk.core, direction) + trail] = None
        out = []
        for text in variants:
            z = self._lex.zipf(strip_edges(text), target)
            out.append(Candidate(direction, text, (target,) if z >= self._lex.threshold else (), z))
        return out

    def _evidence(self, chunk: Chunk, seg: Segment) -> dict:
        window, offset = self._window(chunk, seg)
        ctx = EvidenceContext(chunk, seg, window, offset)
        evidence: dict = {}
        for p in self._providers:
            evidence.update(p.collect(ctx))
        return evidence

    def _window(self, chunk: Chunk, seg: Segment) -> tuple[str, int]:
        base = seg.context if seg.context is not None else seg.text
        pos = chunk.start + (seg.context_offset if seg.context is not None else 0)
        a = max(0, pos - self._ctx)
        return base[a: pos + len(chunk.text) + self._ctx], pos - a

    def _context(self, chunk: Chunk, seg: Segment, idx: int, segments: Sequence[Segment]) -> dict:
        window, offset = self._window(chunk, seg)
        marked = (window[:offset] + "[[" + chunk.text + "]]" + window[offset + len(chunk.text):])
        base = seg.context if seg.context is not None else seg.text
        pos = chunk.start + (seg.context_offset if seg.context is not None else 0)
        if pos - offset > 0:
            marked = "…" + marked
        if pos + len(chunk.text) + self._ctx < len(base):
            marked += "…"
        use_neighbours = seg.context is None
        return {
            "context": marked,
            "previous_segment": _clip(segments[idx - 1].text) if use_neighbours and idx > 0 else None,
            "next_segment": _clip(segments[idx + 1].text) if use_neighbours and idx + 1 < len(segments) else None,
        }


def _clip(text: str, limit: int = 160) -> str:
    return text if len(text) <= limit else text[:limit] + "…"
