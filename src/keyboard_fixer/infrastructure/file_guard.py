"""Path safety: allow-listed roots, size limit, Office lock files, content fingerprint."""
from __future__ import annotations

import hashlib
from pathlib import Path

from ..domain.errors import KeyboardFixerError
from .settings import Settings


class SafeFileGuard:
    def __init__(self, settings: Settings) -> None:
        self._roots = tuple(p.resolve() for p in settings.allowed_dirs)
        self._max_bytes = settings.max_file_mb * 1024 * 1024

    def resolve(self, raw_path: str) -> Path:
        path = Path(raw_path).expanduser().resolve()
        if not any(path.is_relative_to(root) for root in self._roots):
            raise KeyboardFixerError(
                "PATH_NOT_ALLOWED", f"Path is outside the allowed folders: {path}",
                "Ask the user to add the folder to KEYBOARD_FIXER_ALLOWED_DIRS in the MCP server config.")
        if not path.is_file():
            raise KeyboardFixerError("FILE_NOT_FOUND", f"File not found: {path}",
                                     "Check the full path; save the document first if it is still open.")
        if path.stat().st_size > self._max_bytes:
            raise KeyboardFixerError("FILE_TOO_LARGE", f"File is larger than {self._max_bytes // 2**20} MB.",
                                     "Raise KEYBOARD_FIXER_MAX_FILE_MB or split the file.")
        return path

    def ensure_writable(self, path: Path) -> None:
        for lock in ("~$" + path.name[2:], "~$" + path.name):
            if (path.parent / lock).exists():
                raise KeyboardFixerError(
                    "FILE_LOCKED", f"{path.name} is open in Office.",
                    "Ask the user to save and close the document, then try again.")

    def fingerprint(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:16]
