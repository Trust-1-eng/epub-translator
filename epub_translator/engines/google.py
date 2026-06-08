"""Google Translate engine (free, no API key required)."""
from __future__ import annotations

from epub_translator.engines.base import TranslationEngine


class GoogleEngine(TranslationEngine):
    name = "Google Translate"
    chunk_limit = 4500  # Google's per-request hard limit is ~5000 chars.
    chunk_delay = 0.3   # Be polite to avoid temporary IP throttling.

    def __init__(self, source: str = "en", target: str = "ru"):
        from deep_translator import GoogleTranslator

        self._translator = GoogleTranslator(source=source, target=target)

    def _translate_chunk(self, text: str) -> str:
        return self._translator.translate(text)
