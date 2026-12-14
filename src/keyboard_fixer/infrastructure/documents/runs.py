"""Run-aware text replacement: edit a paragraph's logical text without losing formatting."""
from __future__ import annotations

from collections.abc import Sequence

from ...domain.models import Edit


def replace_span(runs: list[str], start: int, end: int, new: str) -> list[str]:
    """Replace logical text [start, end) across `runs`. The replacement takes the formatting
    of the run in which the span starts; fully covered later runs are emptied."""
    out = list(runs)
    pos = 0
    placed = False
    for i, text in enumerate(runs):
        a, b = pos, pos + len(text)
        pos = b
        if not placed:
            if not (a <= start < b):
                continue
            head = text[: start - a]
            if end <= b:                       # span lies inside this run
                out[i] = head + new + text[end - a:]
                return out
            out[i] = head + new
            placed = True
        else:
            if end >= b:
                out[i] = ""
            else:
                out[i] = text[end - a:]
                return out
    if not placed:
        raise ValueError("span outside of paragraph text")
    return out


def apply_edits(runs: list[str], edits: Sequence[Edit]) -> list[str]:
    """Apply non-overlapping edits back-to-front so earlier offsets stay valid."""
    for e in sorted(edits, key=lambda e: e.start, reverse=True):
        runs = replace_span(runs, e.start, e.end, e.new)
    return runs
