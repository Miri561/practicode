from __future__ import annotations

from ..domain.errors import KeyboardFixerError
from ..domain.layout import KeyboardLayout
from ..domain.models import Direction


class ConvertService:
    def __init__(self, layout: KeyboardLayout, max_chars: int = 20_000) -> None:
        self._layout, self._max = layout, max_chars

    def convert(self, text: str, direction: Direction, start: int | None, end: int | None) -> dict:
        if len(text) > self._max:
            raise KeyboardFixerError("TEXT_TOO_LONG", f"Text exceeds {self._max} characters.",
                                     "Convert only the relevant range using start/end.")
        a, b = (start or 0), (len(text) if end is None else end)
        if not (0 <= a <= b <= len(text)):
            raise KeyboardFixerError("INVALID_RANGE", "start/end are outside the text.",
                                     "Use 0 <= start <= end <= len(text).")
        converted = self._layout.convert(text[a:b], direction)
        return {"converted": converted, "range": [a, b], "direction": direction.value,
                "note": "Hebrew has no letter case: when converting he_to_en, choose upper/lower case yourself."}
