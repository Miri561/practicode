"""MCP interface layer: thin tool wrappers only. All logic lives in application/domain."""
from __future__ import annotations

import logging
import sys
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from ..application.apply_service import Correction
from ..container import Container, build_container
from ..domain.models import Direction
from .prompts import FIX_KEYBOARD_LAYOUT
from .responses import tool_guard
from .schemas import CorrectionIn

Mode = Literal["standard", "strict"]

SCAN_FILE_DESC = """\
Scan a saved file for words typed with the wrong keyboard layout (Hebrew typed on an English
layout or the reverse) and return suspects WITH CONTEXT and evidence. It never changes the file
and never decides: you decide.
Use when: the user asks to fix wrong-layout / gibberish text in a .docx, .pptx, .py, .txt, .md or
code file. Start here, then call apply_corrections.
Supported: .docx .pptx .py .txt .md .csv .json .html .js .ts .java .c .cpp .cs .go and similar.
Parameters: path = full path of a SAVED file (ask the user to save open documents first).
mode = 'standard' (every word valid in both languages + likely fixes) or 'strict' (also every
unknown word, e.g. possible names). page = 1-based page number.
Returns: {ok, data:{total_suspects, by_classification, page, pages, has_more, file_hash,
suspects:[{id, location{segment_id,start,end,where,kind}, original, classification,
candidates[{text,valid_in,zipf}], evidence, context, previous_segment, next_segment}]}}.
Constraints: 20 suspects per page; call again with page+1 while has_more is true. Context is
marked with [[ ]]. Errors: FILE_NOT_FOUND, PATH_NOT_ALLOWED, UNSUPPORTED_FORMAT, FILE_TOO_LARGE."""

SCAN_TEXT_DESC = """\
Same analysis as scan_file, for text given directly (pasted in the chat). Nothing is written.
Use when: the user pasted text instead of naming a file. For files, use scan_file.
Parameters: text (max 20000 chars), mode, page as in scan_file.
Returns: the same suspects structure; locations refer to line segments of the given text.
After deciding, write the corrected text in your reply (there is no file to apply to)."""

CONVERT_DESC = """\
Mechanically convert text between the Hebrew and English keyboard layouts (same physical keys).
Use when: you need the exact conversion of a word, a whole sentence, or a PART of a word
(mid-word layout switch). Do not convert by hand: it is error-prone.
Parameters: text; direction = 'he_to_en' (typed on Hebrew layout, meant English) or 'en_to_he';
start/end = optional character range to convert (default: whole text).
Returns: {converted, range, direction}. Case is not restored for he_to_en: choose it yourself."""

APPLY_DESC = """\
Write your decided corrections into a saved file safely. All-or-nothing: if any correction does
not match the file exactly, NOTHING is written.
Use when: after scan_file, for the suspects you decided to fix. Always run with dry_run=true first,
show the user the preview, then repeat with dry_run=false.
Parameters: path; corrections = list of {segment_id,start,end,original,replacement} copied from
scan results, with the final replacement text you chose; dry_run (default true); file_hash from
scan_file (rejects the write if the file changed since).
Returns: dry run -> preview of before/after; real run -> applied count, backup path, new_file_hash.
Creates a timestamped .bak next to the file and keeps formatting (Word/PowerPoint runs).
Errors: TEXT_MISMATCH, STALE_FILE, FILE_LOCKED (document open in Office), OVERLAPPING_CORRECTIONS."""

UNDO_DESC = """\
Restore the most recent backup created by apply_corrections, replacing the current file content.
Use when: the user wants to revert the last fix. Warn them that edits made after the fix are lost.
Parameters: path. Returns: {restored_from, new_file_hash}. Error NO_BACKUP if none exists."""

REMEMBER_DESC = """\
Protect a word (a name, brand, technical term) so future scans never report it.
Use when: the user confirms that a flagged word is a name/term and must not be changed.
Parameters: word = one word, exactly as written. Returns: {protected}."""


def build_server(container: Container | None = None) -> FastMCP:
    c = container or build_container()
    mcp = FastMCP("keyboard-fixer")

    @mcp.tool(description=SCAN_FILE_DESC)
    @tool_guard
    def scan_file(
        path: Annotated[str, Field(description="Full path of a saved file")],
        mode: Annotated[Mode, Field(description="'standard' or 'strict'")] = "standard",
        page: Annotated[int, Field(ge=1, description="1-based page number")] = 1,
    ) -> dict:
        return c.scan.scan_file(path, mode, page)

    @mcp.tool(description=SCAN_TEXT_DESC)
    @tool_guard
    def scan_text(
        text: Annotated[str, Field(max_length=20000, description="Text to analyse")],
        mode: Annotated[Mode, Field(description="'standard' or 'strict'")] = "standard",
        page: Annotated[int, Field(ge=1, description="1-based page number")] = 1,
    ) -> dict:
        return c.scan.scan_text(text, mode, page)

    @mcp.tool(description=CONVERT_DESC)
    @tool_guard
    def convert_text(
        text: Annotated[str, Field(description="Text to convert")],
        direction: Annotated[Literal["he_to_en", "en_to_he"], Field(description="Conversion direction")],
        start: Annotated[int | None, Field(ge=0, description="Optional start offset")] = None,
        end: Annotated[int | None, Field(ge=0, description="Optional end offset (exclusive)")] = None,
    ) -> dict:
        return c.convert.convert(text, Direction(direction), start, end)

    @mcp.tool(description=APPLY_DESC)
    @tool_guard
    def apply_corrections(
        path: Annotated[str, Field(description="Full path of the saved file")],
        corrections: Annotated[list[CorrectionIn], Field(min_length=1, max_length=500,
                               description="Corrections copied from scan results")],
        dry_run: Annotated[bool, Field(description="Preview only (default true)")] = True,
        file_hash: Annotated[str | None, Field(description="file_hash from scan_file")] = None,
    ) -> dict:
        items = [Correction(x.segment_id, x.start, x.end, x.original, x.replacement) for x in corrections]
        return c.apply.apply(path, items, dry_run, file_hash)

    @mcp.tool(description=UNDO_DESC)
    @tool_guard
    def undo_last_fix(path: Annotated[str, Field(description="Full path of the file")]) -> dict:
        return c.apply.undo(path)

    @mcp.tool(description=REMEMBER_DESC)
    @tool_guard
    def remember_term(word: Annotated[str, Field(description="A single word to protect")]) -> dict:
        return c.terms.remember(word)

    @mcp.prompt(description="Step-by-step workflow for fixing wrong-layout text in a file")
    def fix_keyboard_layout(path: str) -> str:
        return FIX_KEYBOARD_LAYOUT.format(path=path)

    return mcp


def main() -> None:
    # stdout is the protocol channel in stdio mode: log to stderr ONLY, never print().
    logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    build_server().run()  # stdio by default
