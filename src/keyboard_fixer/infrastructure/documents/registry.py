from __future__ import annotations

from pathlib import Path

from ...domain.errors import KeyboardFixerError
from ...domain.ports import DocumentAdapter
from .docx_adapter import DocxAdapter
from .pptx_adapter import PptxAdapter
from .text_file import GenericCodeAdapter, PlainTextAdapter, PythonAdapter


class ExtensionRegistry:
    """Adding a format = write an adapter + pass it here (Open/Closed)."""

    def __init__(self, adapters: list[DocumentAdapter] | None = None) -> None:
        self._by_ext: dict[str, DocumentAdapter] = {}
        for adapter in adapters or default_adapters():
            for ext in adapter.extensions:
                self._by_ext[ext] = adapter

    def for_path(self, path: Path) -> DocumentAdapter:
        try:
            return self._by_ext[path.suffix.lower()]
        except KeyError:
            raise KeyboardFixerError(
                "UNSUPPORTED_FORMAT", f"Unsupported file type: {path.suffix or '(none)'}",
                f"Supported: {', '.join(sorted(self._by_ext))}") from None


def default_adapters() -> list[DocumentAdapter]:
    return [DocxAdapter(), PptxAdapter(), PythonAdapter(), GenericCodeAdapter(), PlainTextAdapter()]
