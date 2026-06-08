"""Anthropic Claude API engine — best quality, requires API key."""
from __future__ import annotations

import json
import urllib.request

from epub_translator.engines.base import TranslationEngine


_LANG_NAMES = {
    "en": "English",
    "ru": "Russian",
    "uk": "Ukrainian",
    "de": "German",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "pt": "Portuguese",
    "pl": "Polish",
}


def _lang_name(code: str) -> str:
    """Return the English name of a language code, or the code itself."""
    return _LANG_NAMES.get(code.lower(), code)


class ClaudeEngine(TranslationEngine):
    name = "Claude API"
    chunk_limit = 12000  # LLMs handle larger contexts well.
    chunk_delay = 0.0    # Anthropic SDK handles rate limiting via 429 responses.

    API_URL = "https://api.anthropic.com/v1/messages"

    def __init__(
        self,
        api_key: str,
        source: str = "en",
        target: str = "ru",
        model: str = "claude-sonnet-4-6",
        max_tokens: int = 4096,
        timeout: int = 120,
    ):
        self._api_key = api_key
        self._source = _lang_name(source)
        self._target = _lang_name(target)
        self._model = model
        self._max_tokens = max_tokens
        self._timeout = timeout

    def _translate_chunk(self, text: str) -> str:
        prompt = (
            f"Translate the following {self._source} text to {self._target}. "
            f"Preserve all formatting, technical terms where appropriate, "
            f"and convey the exact meaning naturally. "
            f"Return only the translation, nothing else.\n\n{text}"
        )
        body = json.dumps(
            {
                "model": self._model,
                "max_tokens": self._max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
        ).encode()
        req = urllib.request.Request(
            self.API_URL,
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        with urllib.request.urlopen(req, timeout=self._timeout) as resp:
            payload = json.loads(resp.read())
        return payload["content"][0]["text"]
