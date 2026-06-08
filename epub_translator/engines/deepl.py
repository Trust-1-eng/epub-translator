"""DeepL Free API engine — 500,000 characters/month free tier."""
from __future__ import annotations

from epub_translator.engines.base import TranslationEngine


class DeepLEngine(TranslationEngine):
    name = "DeepL"
    chunk_limit = 4500
    chunk_delay = 0.2

    def __init__(self, api_key: str, source: str = "EN", target: str = "RU"):
        from deep_translator import DeeplTranslator

        self._translator = DeeplTranslator(
            api_key=api_key,
            source=source.upper(),
            target=target.upper(),
        )

    def _translate_chunk(self, text: str) -> str:
        return self._translator.translate(text)
