import pytest

from keyboard_fixer.container import build_container
from keyboard_fixer.infrastructure.settings import Settings


class FakeSource:
    """Tiny in-memory dictionary: proves the domain does not depend on wordfreq (DI)."""
    WORDS = {
        "he": {"קניתי", "את", "הבגד", "במידה", "עם", "הלכתי", "גולדברג", "שלום", "בית", "ספר"},
        "en": {"small", "go", "home", "self", "name", "hello", "world", "def"},
    }

    def zipf(self, word: str, lang: str) -> float:
        return 5.0 if word.lower() in self.WORDS[lang] else 0.0


@pytest.fixture
def container(tmp_path):
    settings = Settings(allowed_dirs=(tmp_path,), terms_file=tmp_path / "terms.json")
    return build_container(settings, source=FakeSource())
