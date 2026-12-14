from __future__ import annotations

import json
from pathlib import Path

from ..domain.layout import KeyboardLayout

_DATA = Path(__file__).parent / "data" / "layouts"


def load_layout(name: str = "he_il_qwerty") -> KeyboardLayout:
    raw = json.loads((_DATA / f"{name}.json").read_text(encoding="utf-8"))
    return KeyboardLayout(raw["name"], [(a, b) for a, b in raw["pairs"]])
