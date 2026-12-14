"""Word (.docx) via python-docx. Segment = paragraph; edits are mapped back onto runs."""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from ...domain.errors import KeyboardFixerError
from ...domain.models import Edit, Segment
from .runs import apply_edits

_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
_RUNS = ("./w:r | ./w:hyperlink/w:r | ./w:ins/w:r | ./w:smartTag/w:r | "
         "./w:sdt/w:sdtContent/w:r | ./w:fldSimple/w:r")


def _paragraphs(doc) -> Iterator[tuple[str, str, str, object]]:
    roots = [("body", doc.element.body)]
    for i, sec in enumerate(doc.sections, start=1):
        for label, part in (("header", sec.header), ("footer", sec.footer),
                            ("first-page header", sec.first_page_header),
                            ("first-page footer", sec.first_page_footer)):
            if not part.is_linked_to_previous:
                roots.append((f"section {i} {label}", part._element))
    n = 0
    for label, root in roots:
        for p in root.iter(qn("w:p")):
            if any(a.tag == _FALLBACK for a in p.iterancestors()):
                continue  # duplicate copy of a text box kept for old Word versions
            n += 1
            tags = {a.tag for a in p.iterancestors()}
            kind = "textbox" if qn("w:txbxContent") in tags else "table_cell" if qn("w:tc") in tags else "paragraph"
            if label != "body":
                kind = label.split(" ", 2)[-1].replace(" ", "_")
            yield f"d{n}", kind, f"{label} · paragraph {n}", p


def _runs(p) -> list:
    return p.xpath(_RUNS)


def _run_text(r) -> str:
    return r.text or ""


def _set_run_text(r, text: str) -> None:
    if r.xpath(".//w:drawing | .//w:pict | .//w:object"):
        raise KeyboardFixerError("UNSUPPORTED_CONTENT", "A run containing an embedded object cannot be edited.",
                                 "Skip this correction or edit it manually in Word.")
    r.text = text


class DocxAdapter:
    extensions = (".docx",)

    def read(self, path: Path) -> list[Segment]:
        doc = Document(str(path))
        segs = []
        for sid, kind, where, p in _paragraphs(doc):
            text = "".join(_run_text(r) for r in _runs(p))
            if text.strip():
                segs.append(Segment(sid, kind, text, where))
        return segs

    def write(self, src: Path, dst: Path, edits: Mapping[str, Sequence[Edit]]) -> None:
        doc = Document(str(src))
        for sid, _, _, p in _paragraphs(doc):
            if sid not in edits:
                continue
            runs = _runs(p)
            before = [_run_text(r) for r in runs]
            after = apply_edits(before, edits[sid])
            for r, old, new in zip(runs, before, after, strict=False):
                if old != new:
                    _set_run_text(r, new)
        doc.save(str(dst))
