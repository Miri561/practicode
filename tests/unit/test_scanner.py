from keyboard_fixer.domain.models import Classification


def scan(container, text, mode="standard"):
    return container.scan.scan_text(text, mode, 1)["suspects"]


def test_mixed_sentence_with_misrouted_english_word(container):
    s = scan(container, "קניתי את הבגד במידה דצשךך")
    assert [x["original"] for x in s] == ["דצשךך"]
    assert s[0]["classification"] == Classification.CONVERSION_LIKELY
    assert s[0]["candidates"][0]["text"] == "small"


def test_ambiguous_word_is_always_sent_to_the_model(container):
    s = scan(container, "הלכתי עם הבית")
    assert s[0]["original"] == "עם" and s[0]["classification"] == Classification.BOTH_VALID
    assert "[[עם]]" in s[0]["context"]
    assert s[0]["previous_segment"] is None


def test_name_not_in_dictionary_is_left_alone(container):
    assert scan(container, "שלום דוידוביץ") == []


def test_unknown_words_visible_in_strict_mode(container):
    s = scan(container, "שלום דוידוביץ", mode="strict")
    assert s and s[0]["classification"] == Classification.UNKNOWN_BOTH


def test_orthography_violation_is_reported_even_in_standard(container):
    s = scan(container, "שלום מךלם")   # final letter inside a word: impossible in Hebrew
    assert s and s[0]["evidence"]["hebrew_orthography_ok"] is False


def test_protected_term_is_skipped(container):
    container.terms.remember("דצשךך")
    assert scan(container, "במידה דצשךך") == []


def test_trailing_punctuation_variants(container):
    s = scan(container, "במידה דצשךךץ")  # "small." typed on the Hebrew layout
    assert s[0]["candidates"][0]["text"] == "small."


def test_english_typed_hebrew(container):
    s = scan(container, "hello akuo")
    assert s[0]["original"] == "akuo" and s[0]["candidates"][0]["text"] == "שלום"


def test_code_identifier_typed_in_hebrew(container, tmp_path):
    f = tmp_path / "a.py"
    f.write_text("class A:\n    def f(דקךכ):\n        return דקךכ.name  # שלום\n", encoding="utf-8")
    r = container.scan.scan_file(str(f), "standard", 1)
    originals = {s["original"]: s for s in r["suspects"]}
    assert originals["דקךכ"]["candidates"][0]["text"] == "self"
    assert originals["דקךכ"]["location"]["kind"] == "identifier"
    assert "שלום" not in originals          # legitimate Hebrew comment untouched
