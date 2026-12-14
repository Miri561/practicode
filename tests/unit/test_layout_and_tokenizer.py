from keyboard_fixer.domain.models import Direction
from keyboard_fixer.domain.tokenizer import iter_chunks
from keyboard_fixer.infrastructure.layout_loader import load_layout

L = load_layout()


def test_known_conversions():
    assert L.convert("עם", Direction.HE_TO_EN) == "go"
    assert L.convert("דצשךך", Direction.HE_TO_EN) == "small"
    assert L.convert("קניתי", Direction.HE_TO_EN) == "ebh,h"
    assert L.convert("akuo", Direction.EN_TO_HE) == "שלום"


def test_round_trip_over_every_key():
    for en in "qwertyuiop[]asdfghjkl;'zxcvbnm,./`":
        he = L.convert(en, Direction.EN_TO_HE)
        assert L.convert(he, Direction.HE_TO_EN) == en


def test_uppercase_folds_to_lowercase_keys():
    assert L.convert("SMALL", Direction.EN_TO_HE) == "דצשךך"


def test_chunks_split_hyphen_and_script_changes():
    texts = [(c.text, c.script) for c in iter_chunks("ה-API הAPI שלום, hello.")]
    assert ("API", "en") in texts and ("שלום,", "he") in texts and ("hello.", "en") in texts
    glued = [c for c in iter_chunks("הAPI") if c.glued]
    assert len(glued) == 2


def test_urls_emails_are_not_chunk_candidates_after_filter():
    from keyboard_fixer.domain.scanner import _NON_WORD
    assert _NON_WORD.search("https://x.y") and _NON_WORD.search("a@b.c") and _NON_WORD.search("abc123")
