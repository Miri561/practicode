"""Immutable value objects shared by all layers. Pure Python, no dependencies."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Direction(StrEnum):
    HE_TO_EN = "he_to_en"  # text was typed on the Hebrew layout, meant English
    EN_TO_HE = "en_to_he"  # text was typed on the English layout, meant Hebrew

    @property
    def source_lang(self) -> str:
        return "he" if self is Direction.HE_TO_EN else "en"

    @property
    def target_lang(self) -> str:
        return "en" if self is Direction.HE_TO_EN else "he"


class Classification(StrEnum):
    BOTH_VALID = "both_valid"              # real word in both readings: model must decide
    CONVERSION_LIKELY = "conversion_likely"  # original is not a word, conversion is
    UNKNOWN_BOTH = "unknown_both"          # not a word either way: name, term, or gibberish
    HEBREW_IN_CODE = "hebrew_in_code"      # Hebrew letters where code is expected


@dataclass(frozen=True)
class Segment:
    """A unit of text the scanner can read: paragraph, comment, string, slide text..."""
    id: str
    kind: str
    text: str
    where: str
    context: str | None = None   # optional wider text (e.g. the source line of a code token)
    context_offset: int = 0      # where `text` starts inside `context`


@dataclass(frozen=True)
class Edit:
    start: int
    end: int
    new: str


@dataclass(frozen=True)
class Candidate:
    direction: Direction
    text: str
    valid_in: tuple[str, ...]
    zipf: float


@dataclass(frozen=True)
class Suspect:
    id: str
    segment_id: str
    kind: str
    where: str
    start: int
    end: int
    original: str
    classification: Classification
    original_valid_in: tuple[str, ...]
    candidates: tuple[Candidate, ...]
    evidence: dict[str, Any] = field(default_factory=dict)
    context: str = ""
    previous_segment: str | None = None
    next_segment: str | None = None

    def original_core(self) -> str:
        return self.evidence.get("original_core", self.original)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "location": {
                "segment_id": self.segment_id, "kind": self.kind, "where": self.where,
                "start": self.start, "end": self.end,
            },
            "original": self.original,
            "original_valid_in": list(self.original_valid_in),
            "classification": self.classification.value,
            "candidates": [
                {"direction": c.direction.value, "text": c.text,
                 "valid_in": list(c.valid_in), "zipf": c.zipf}
                for c in self.candidates
            ],
            "evidence": self.evidence,
            "context": self.context,
            "previous_segment": self.previous_segment,
            "next_segment": self.next_segment,
        }
