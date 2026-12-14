"""Use case: validate corrections against the file as it is now, then write them safely."""
from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from ..domain.errors import KeyboardFixerError
from ..domain.models import Edit
from ..domain.ports import AdapterRegistry, BackupStore, FileGuard


@dataclass(frozen=True)
class Correction:
    segment_id: str
    start: int
    end: int
    original: str
    replacement: str


class ApplyService:
    def __init__(self, guard: FileGuard, registry: AdapterRegistry, backups: BackupStore) -> None:
        self._guard, self._registry, self._backups = guard, registry, backups

    def apply(self, raw_path: str, corrections: list[Correction], dry_run: bool,
              expected_hash: str | None) -> dict[str, Any]:
        path = self._guard.resolve(raw_path)
        if expected_hash and self._guard.fingerprint(path) != expected_hash:
            raise KeyboardFixerError("STALE_FILE", "The file changed since it was scanned.",
                                     "Run scan_file again and rebuild the corrections.")
        adapter = self._registry.for_path(path)
        segments = {s.id: s for s in adapter.read(path)}
        edits = self._validate(segments, corrections)

        preview = [self._preview(segments[c.segment_id].text, c) | {"segment_id": c.segment_id,
                   "where": segments[c.segment_id].where} for c in corrections]
        if dry_run:
            return {"dry_run": True, "would_apply": len(corrections), "preview": preview,
                    "next_step": "Show the preview to the user; call again with dry_run=false to write."}

        self._guard.ensure_writable(path)
        backup = self._backups.create(path)
        tmp = path.with_name(f".{path.name}.tmp{path.suffix}")
        try:
            adapter.write(path, tmp, edits)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        return {"dry_run": False, "applied": len(corrections), "backup": str(backup),
                "new_file_hash": self._guard.fingerprint(path), "preview": preview,
                "note": "If the document is open, reload it. undo_last_fix restores the backup."}

    @staticmethod
    def _validate(segments, corrections: list[Correction]) -> dict[str, list[Edit]]:
        grouped: dict[str, list[Edit]] = defaultdict(list)
        for c in corrections:
            seg = segments.get(c.segment_id)
            if seg is None:
                raise KeyboardFixerError("SEGMENT_NOT_FOUND", f"Unknown segment_id {c.segment_id!r}.",
                                         "Copy segment_id/start/end from a scan_file result.")
            actual = seg.text[c.start:c.end]
            if actual != c.original:
                raise KeyboardFixerError(
                    "TEXT_MISMATCH",
                    f"At {seg.where} [{c.start}:{c.end}] the text is {actual!r}, not {c.original!r}.",
                    "The document changed or the offsets are wrong. Re-scan and retry. Nothing was written.")
            grouped[c.segment_id].append(Edit(c.start, c.end, c.replacement))
        for sid, edits in grouped.items():
            ordered = sorted(edits, key=lambda e: e.start)
            if any(a.end > b.start for a, b in zip(ordered, ordered[1:], strict=False)):
                raise KeyboardFixerError("OVERLAPPING_CORRECTIONS", f"Corrections overlap in segment {sid}.",
                                         "Each character may be corrected only once.")
        return dict(grouped)

    @staticmethod
    def _preview(text: str, c: Correction, pad: int = 40) -> dict[str, str]:
        a, b = max(0, c.start - pad), c.end + pad
        return {"before": text[a:c.start] + "[[" + c.original + "]]" + text[c.end:b],
                "after": text[a:c.start] + "[[" + c.replacement + "]]" + text[c.end:b]}

    def undo(self, raw_path: str) -> dict[str, Any]:
        path = self._guard.resolve(raw_path)
        self._guard.ensure_writable(path)
        used = self._backups.restore_latest(path)
        return {"restored_from": str(used), "new_file_hash": self._guard.fingerprint(path)}
