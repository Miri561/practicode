import pytest
from docx import Document
from pptx import Presentation
from pptx.util import Inches

from keyboard_fixer.application.apply_service import Correction
from keyboard_fixer.domain.errors import KeyboardFixerError


def first_suspect(container, path):
    r = container.scan.scan_file(str(path), "standard", 1)
    return r, r["suspects"][0]


def to_correction(s, replacement):
    loc = s["location"]
    return Correction(loc["segment_id"], loc["start"], loc["end"], s["original"], replacement)


def test_docx_word_split_across_runs_keeps_formatting(container, tmp_path):
    path = tmp_path / "doc.docx"
    d = Document()
    p = d.add_paragraph("קניתי את הבגד במידה ")
    p.add_run("דצש").bold = True
    p.add_run("ךך").italic = True
    t = d.add_table(rows=1, cols=1)
    t.cell(0, 0).text = "שלום"
    d.save(path)

    r, s = first_suspect(container, path)
    assert s["original"] == "דצשךך"
    container.apply.apply(str(path), [to_correction(s, "SMALL")], dry_run=False, expected_hash=r["file_hash"])

    out = Document(path)
    runs = out.paragraphs[0].runs
    assert "".join(x.text for x in runs) == "קניתי את הבגד במידה SMALL"
    assert runs[1].text == "SMALL" and runs[1].bold   # formatting of the run where the word began
    assert list(path.parent.glob("doc.docx.*.bak"))   # backup created


def test_pptx_slide_and_table(container, tmp_path):
    path = tmp_path / "deck.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "במידה דצשךך"
    tbl = slide.shapes.add_table(1, 1, Inches(1), Inches(2), Inches(3), Inches(1)).table
    tbl.cell(0, 0).text = "hello akuo"
    prs.save(path)

    r = container.scan.scan_file(str(path), "standard", 1)
    by = {s["original"]: s for s in r["suspects"]}
    corrections = [to_correction(by["דצשךך"], "small"), to_correction(by["akuo"], "שלום")]
    container.apply.apply(str(path), corrections, dry_run=False, expected_hash=None)
    out = Presentation(path)
    texts = [sh.text_frame.text for sh in out.slides[0].shapes if sh.has_text_frame]
    assert "במידה small" in texts
    assert out.slides[0].shapes[1].table.cell(0, 0).text == "hello שלום"


def test_text_file_preserves_crlf_and_bom(container, tmp_path):
    path = tmp_path / "n.txt"
    path.write_bytes("\ufeffבמידה דצשךך\r\nשלום\r\n".encode("utf-8"))
    _, s = first_suspect(container, path)
    container.apply.apply(str(path), [to_correction(s, "small")], dry_run=False, expected_hash=None)
    assert path.read_bytes() == "\ufeffבמידה small\r\nשלום\r\n".encode("utf-8")


def test_dry_run_writes_nothing_and_mismatch_is_all_or_nothing(container, tmp_path):
    path = tmp_path / "n.txt"
    path.write_text("במידה דצשךך", encoding="utf-8")
    before = path.read_bytes()
    _, s = first_suspect(container, path)
    res = container.apply.apply(str(path), [to_correction(s, "small")], dry_run=True, expected_hash=None)
    assert res["dry_run"] and path.read_bytes() == before
    bad = Correction(s["location"]["segment_id"], 0, 3, "xxx", "y")
    with pytest.raises(KeyboardFixerError) as e:
        container.apply.apply(str(path), [to_correction(s, "small"), bad], dry_run=False, expected_hash=None)
    assert e.value.code == "TEXT_MISMATCH" and path.read_bytes() == before


def test_stale_hash_and_undo(container, tmp_path):
    path = tmp_path / "n.txt"
    path.write_text("במידה דצשךך", encoding="utf-8")
    r, s = first_suspect(container, path)
    path.write_text("במידה דצשךך!", encoding="utf-8")
    with pytest.raises(KeyboardFixerError) as e:
        container.apply.apply(str(path), [to_correction(s, "small")], False, r["file_hash"])
    assert e.value.code == "STALE_FILE"
    container.apply.apply(str(path), [to_correction(s, "small")], False, None)
    container.apply.undo(str(path))
    assert path.read_text(encoding="utf-8") == "במידה דצשךך!"


def test_path_outside_allowed_dirs_is_rejected(container, tmp_path_factory):
    other = tmp_path_factory.mktemp("elsewhere") / "x.txt"
    other.write_text("hi", encoding="utf-8")
    with pytest.raises(KeyboardFixerError) as e:
        container.scan.scan_file(str(other), "standard", 1)
    assert e.value.code == "PATH_NOT_ALLOWED"


def test_python_file_only_comments_strings_identifiers_are_touched(container, tmp_path):
    path = tmp_path / "m.py"
    path.write_text('x = "hello akuo"  # במידה דצשךך\nprint(x)\n', encoding="utf-8")
    r = container.scan.scan_file(str(path), "standard", 1)
    fixes = {'akuo"': 'שלום"', "דצשךך": "small"}   # candidate text already contains the closing quote
    corrections = [to_correction(s, fixes[s["original"]]) for s in r["suspects"]]
    container.apply.apply(str(path), corrections, False, None)
    assert path.read_text(encoding="utf-8") == 'x = "hello שלום"  # במידה small\nprint(x)\n'
