from keyboard_fixer.domain.models import Edit
from keyboard_fixer.infrastructure.documents.runs import apply_edits, replace_span


def test_span_inside_one_run():
    assert replace_span(["abc def"], 4, 7, "XYZ") == ["abc XYZ"]


def test_span_across_runs_keeps_first_run_formatting_slot():
    runs = ["מידה ", "דצש", "ךך"]
    assert replace_span(runs, 5, 10, "small") == ["מידה ", "small", ""]


def test_span_starting_at_run_boundary_uses_next_run():
    assert replace_span(["ab", "cd"], 2, 4, "X") == ["ab", "X"]


def test_multiple_edits_back_to_front():
    assert apply_edits(["aa bb cc"], [Edit(0, 2, "X"), Edit(6, 8, "Z")]) == ["X bb Z"]
