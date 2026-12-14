"""PowerPoint (.pptx) via python-pptx. Segment = paragraph (slides, tables, groups, notes)."""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn

from ...domain.models import Edit, Segment
from .runs import apply_edits


def _paragraphs(prs) -> Iterator[tuple[str, str, str, object]]:
    for i, slide in enumerate(prs.slides, start=1):
        parts = [(f"s{i}p", "slide_text", f"slide {i}", slide._element)]
        if slide.has_notes_slide:
            parts.append((f"s{i}n", "notes", f"slide {i} notes", slide.notes_slide._element))
        for prefix, kind, where, root in parts:
            for k, p in enumerate(root.iter(qn("a:p")), start=1):
                in_table = any(a.tag == qn("a:tc") for a in p.iterancestors())
                yield f"{prefix}{k}", "table_cell" if in_table else kind, f"{where} · paragraph {k}", p


def _runs(p) -> list:
    return p.xpath("./a:r")


def _text(r) -> str:
    t = r.find(qn("a:t"))
    return (t.text or "") if t is not None else ""


class PptxAdapter:
    extensions = (".pptx",)

    def read(self, path: Path) -> list[Segment]:
        prs = Presentation(str(path))
        segs = []
        for sid, kind, where, p in _paragraphs(prs):
            text = "".join(_text(r) for r in _runs(p))
            if text.strip():
                segs.append(Segment(sid, kind, text, where))
        return segs

    def write(self, src: Path, dst: Path, edits: Mapping[str, Sequence[Edit]]) -> None:
        prs = Presentation(str(src))
        for sid, _, _, p in _paragraphs(prs):
            if sid not in edits:
                continue
            runs = _runs(p)
            before = [_text(r) for r in runs]
            after = apply_edits(before, edits[sid])
            for r, old, new in zip(runs, before, after, strict=False):
                if old != new:
                    r.find(qn("a:t")).text = new
        prs.save(str(dst))
