from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from ..domain.errors import KeyboardFixerError


class SiblingBackupStore:
    """Keeps timestamped copies next to the file: report.docx.20261209-101500.bak"""

    def __init__(self, keep: int = 5) -> None:
        self._keep = keep

    def _all(self, path: Path) -> list[Path]:
        return sorted(path.parent.glob(f"{path.name}.*.bak"))

    def create(self, path: Path) -> Path:
        backup = path.with_name(f"{path.name}.{time.strftime('%Y%m%d-%H%M%S')}.bak")
        shutil.copy2(path, backup)
        for old in self._all(path)[: -self._keep]:
            old.unlink(missing_ok=True)
        return backup

    def restore_latest(self, path: Path) -> Path:
        backups = self._all(path)
        if not backups:
            raise KeyboardFixerError("NO_BACKUP", f"No backup found for {path.name}.",
                                     "Backups are created automatically by apply_corrections.")
        latest = backups[-1]
        tmp = path.with_name(f".{path.name}.restore.tmp")
        shutil.copy2(latest, tmp)
        os.replace(tmp, path)
        latest.unlink()
        return latest
