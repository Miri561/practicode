"""Runtime configuration, read from environment variables (set in the host's MCP config)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    allowed_dirs: tuple[Path, ...] = field(default_factory=lambda: (Path.home(),))
    max_file_mb: int = 20
    valid_zipf_threshold: float = 2.5
    page_size: int = 20
    context_chars: int = 150
    terms_file: Path = field(default_factory=lambda: Path.home() / ".keyboard_fixer" / "protected_terms.json")
    keep_backups: int = 5

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        dirs = env.get("KEYBOARD_FIXER_ALLOWED_DIRS")
        allowed = tuple(Path(d).expanduser() for d in dirs.split(os.pathsep) if d) if dirs else (Path.home(),)
        return cls(
            allowed_dirs=allowed,
            max_file_mb=int(env.get("KEYBOARD_FIXER_MAX_FILE_MB", 20)),
            valid_zipf_threshold=float(env.get("KEYBOARD_FIXER_ZIPF_THRESHOLD", 2.5)),
            page_size=int(env.get("KEYBOARD_FIXER_PAGE_SIZE", 20)),
            terms_file=Path(env.get("KEYBOARD_FIXER_TERMS_FILE", Path.home() / ".keyboard_fixer" / "protected_terms.json")),
        )
