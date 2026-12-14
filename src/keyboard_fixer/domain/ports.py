"""Interfaces (ports) that inner layers depend on and outer layers implement."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from .models import Edit, Segment


class WordFrequencySource(Protocol):
    def zipf(self, word: str, lang: str) -> float:
        """Zipf frequency (0 = unknown, ~3 = rare, ~6 = very common)."""


class ProtectedTerms(Protocol):
    def is_protected(self, word: str) -> bool: ...
    def add(self, word: str) -> None: ...


class DocumentAdapter(Protocol):
    extensions: tuple[str, ...]

    def read(self, path: Path) -> list[Segment]: ...

    def write(self, src: Path, dst: Path, edits: Mapping[str, Sequence[Edit]]) -> None:
        """Write `src` with `edits` (per segment id, non-overlapping) applied, to `dst`."""


class AdapterRegistry(Protocol):
    def for_path(self, path: Path) -> DocumentAdapter: ...


class FileGuard(Protocol):
    def resolve(self, raw_path: str) -> Path:
        """Validate and normalise a user-supplied path, or raise KeyboardFixerError."""

    def fingerprint(self, path: Path) -> str: ...


class BackupStore(Protocol):
    def create(self, path: Path) -> Path: ...
    def restore_latest(self, path: Path) -> Path: ...
