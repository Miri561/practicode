"""Plain-text and code adapters. Shared splice-based writer; subclasses only define splitting."""
from __future__ import annotations

import io
import re
import tokenize
from collections.abc import Mapping, Sequence
from pathlib import Path

from ...domain.errors import KeyboardFixerError
from ...domain.models import Edit, Segment


def decode(data: bytes) -> tuple[str, str]:
    """Return (text, encoding). Newlines are preserved byte-for-byte."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig"
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        try:
            return data.decode("cp1255"), "cp1255"
        except UnicodeDecodeError as exc:
            raise KeyboardFixerError("UNSUPPORTED_ENCODING", "File is not UTF-8 or Windows-1255.",
                                     "Convert the file to UTF-8 first.") from exc


class SplicingTextAdapter:
    extensions: tuple[str, ...] = ()

    def split(self, text: str) -> list[tuple[Segment, int]]:  # (segment, absolute offset)
        raise NotImplementedError

    def read(self, path: Path) -> list[Segment]:
        text, _ = decode(path.read_bytes())
        return [seg for seg, _ in self.split(text)]

    def split_text(self, text: str) -> list[Segment]:
        return [seg for seg, _ in self.split(text)]

    def write(self, src: Path, dst: Path, edits: Mapping[str, Sequence[Edit]]) -> None:
        text, enc = decode(src.read_bytes())
        absolute: list[Edit] = []
        for seg, base in self.split(text):
            for e in edits.get(seg.id, ()):
                absolute.append(Edit(base + e.start, base + e.end, e.new))
        for e in sorted(absolute, key=lambda e: e.start, reverse=True):
            text = text[: e.start] + e.new + text[e.end:]
        dst.write_bytes(text.encode(enc))


class PlainTextAdapter(SplicingTextAdapter):
    """One segment per line (line endings are not part of the segment, so they survive)."""
    extensions = (".txt", ".md", ".csv", ".json", ".html", ".xml", ".yaml", ".yml", ".ini", ".toml", ".rst", ".log")

    def split(self, text: str) -> list[tuple[Segment, int]]:
        out, pos = [], 0
        for n, line in enumerate(text.splitlines(keepends=True), start=1):
            body = line.rstrip("\r\n")
            if body.strip():
                out.append((Segment(f"t{n}", "line", body, f"line {n}"), pos))
            pos += len(line)
        return out


_GENERIC = re.compile(
    r"(?P<comment>//[^\n]*|/\*.*?\*/|#[^\n]*)"
    r"|(?P<string>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`[^`]*`)",
    re.DOTALL,
)


def _line_info(text: str) -> tuple[list[int], list[str]]:
    starts, lines, pos = [], text.split("\n"), 0
    for ln in lines:
        starts.append(pos)
        pos += len(ln) + 1
    return starts, lines


class GenericCodeAdapter(SplicingTextAdapter):
    """Heuristic splitter for C-like / script languages: comments, strings, and remaining code."""
    extensions = (".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs",
                  ".php", ".rb", ".sh", ".css", ".sql", ".kt", ".swift", ".vue")

    def split(self, text: str) -> list[tuple[Segment, int]]:
        starts, lines = _line_info(text)
        out: list[tuple[Segment, int]] = []

        def add(kind: str, a: int, b: int) -> None:
            if b <= a or not text[a:b].strip():
                return
            row = max(i for i, s in enumerate(starts) if s <= a)
            seg = Segment(f"c{len(out) + 1}", kind, text[a:b], f"line {row + 1} ({kind})",
                          context=lines[row], context_offset=a - starts[row])
            out.append((seg, a))

        last = 0
        for m in _GENERIC.finditer(text):
            add("code", last, m.start())
            add(m.lastgroup or "code", m.start(), m.end())
            last = m.end()
        add("code", last, len(text))
        return out


class PythonAdapter(GenericCodeAdapter):
    """Uses Python's own tokenizer, so only comments, strings and identifiers are inspected."""
    extensions = (".py", ".pyw")

    def split(self, text: str) -> list[tuple[Segment, int]]:
        starts, lines = _line_info(text)
        out: list[tuple[Segment, int]] = []
        fstring_mid = getattr(tokenize, "FSTRING_MIDDLE", -1)
        try:
            for tok in tokenize.generate_tokens(io.StringIO(text).readline):
                kind = {tokenize.COMMENT: "comment", tokenize.STRING: "string",
                        fstring_mid: "string", tokenize.NAME: "identifier"}.get(tok.type)
                if not kind:
                    continue
                (r1, c1), (r2, c2) = tok.start, tok.end
                a, b = starts[r1 - 1] + c1, starts[r2 - 1] + c2
                ctx = "\n".join(lines[r1 - 1: r2])
                out.append((Segment(f"p{len(out) + 1}", kind, text[a:b], f"line {r1} ({kind})",
                                    context=ctx, context_offset=c1), a))
        except (tokenize.TokenError, IndentationError, SyntaxError):
            return super().split(text)  # broken file: fall back to the generic splitter
        return out
