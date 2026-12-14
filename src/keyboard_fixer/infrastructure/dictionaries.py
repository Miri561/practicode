"""Word-frequency sources. The domain only sees the WordFrequencySource port."""
from __future__ import annotations

from functools import lru_cache


class WordfreqSource:
    """Backed by the `wordfreq` package (Hebrew + English, includes common names)."""

    def __init__(self) -> None:
        from wordfreq import zipf_frequency  # imported lazily: heavy import
        # per-instance cache (a decorator on the method would keep `self` alive forever)
        self.zipf = lru_cache(maxsize=100_000)(lambda word, lang: float(zipf_frequency(word, lang)))
