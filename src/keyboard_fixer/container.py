"""Composition root: the only place where concrete classes are wired together."""
from __future__ import annotations

from dataclasses import dataclass

from .application.apply_service import ApplyService
from .application.convert_service import ConvertService
from .application.scan_service import ScanService
from .application.terms_service import TermsService
from .domain.evidence import GluedEvidence, NeighborScriptEvidence, OrthographyEvidence
from .domain.lexicon import Lexicon
from .domain.ports import WordFrequencySource
from .domain.scanner import Scanner
from .infrastructure.backup import SiblingBackupStore
from .infrastructure.dictionaries import WordfreqSource
from .infrastructure.documents.registry import ExtensionRegistry
from .infrastructure.documents.text_file import PlainTextAdapter
from .infrastructure.file_guard import SafeFileGuard
from .infrastructure.layout_loader import load_layout
from .infrastructure.protected_terms import JsonProtectedTerms
from .infrastructure.settings import Settings


@dataclass(frozen=True)
class Container:
    scan: ScanService
    convert: ConvertService
    apply: ApplyService
    terms: TermsService


def build_container(settings: Settings | None = None, source: WordFrequencySource | None = None) -> Container:
    settings = settings or Settings.from_env()
    layout = load_layout()
    guard = SafeFileGuard(settings)
    terms = JsonProtectedTerms(settings.terms_file)
    scanner = Scanner(
        layout, Lexicon(source or WordfreqSource(), settings.valid_zipf_threshold), terms,
        providers=[OrthographyEvidence(), NeighborScriptEvidence(), GluedEvidence()],
        context_chars=settings.context_chars,
    )
    registry = ExtensionRegistry()
    return Container(
        scan=ScanService(guard, registry, scanner, PlainTextAdapter().split_text, settings.page_size),
        convert=ConvertService(layout),
        apply=ApplyService(guard, registry, SiblingBackupStore(settings.keep_backups)),
        terms=TermsService(terms),
    )
