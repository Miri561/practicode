"""Use case: scan a file or pasted text and return a page of suspects."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any

from ..domain.errors import KeyboardFixerError
from ..domain.models import Suspect
from ..domain.ports import AdapterRegistry, FileGuard
from ..domain.scanner import Scanner


class ScanService:
    def __init__(self, guard: FileGuard, registry: AdapterRegistry, scanner: Scanner,
                 plain_splitter, page_size: int = 20) -> None:
        self._guard, self._registry, self._scanner = guard, registry, scanner
        self._split_text, self._page_size = plain_splitter, page_size

    def scan_file(self, raw_path: str, mode: str, page: int) -> dict[str, Any]:
        path = self._guard.resolve(raw_path)
        segments = self._registry.for_path(path).read(path)
        suspects = self._scanner.scan(segments, strict=(mode == "strict"))
        data = self._page(suspects, page)
        data.update(file=str(path), file_hash=self._guard.fingerprint(path),
                    segments_scanned=len(segments), mode=mode)
        return data

    def scan_text(self, text: str, mode: str, page: int) -> dict[str, Any]:
        segments = self._split_text(text)
        data = self._page(self._scanner.scan(segments, strict=(mode == "strict")), page)
        data.update(mode=mode, segments_scanned=len(segments))
        return data

    def _page(self, suspects: list[Suspect], page: int) -> dict[str, Any]:
        pages = max(1, math.ceil(len(suspects) / self._page_size))
        if page > pages:
            raise KeyboardFixerError("PAGE_OUT_OF_RANGE", f"Page {page} does not exist (1..{pages}).",
                                     "Use a page number from 1 to the reported `pages`.")
        chunk = suspects[(page - 1) * self._page_size: page * self._page_size]
        return {
            "total_suspects": len(suspects),
            "by_classification": dict(Counter(s.classification.value for s in suspects)),
            "page": page, "pages": pages, "has_more": page < pages,
            "suspects": [s.to_dict() for s in chunk],
        }
