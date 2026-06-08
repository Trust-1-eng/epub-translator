"""Abstract base for translation engines.

Subclasses implement :meth:`_translate_chunk` for chunks under
:attr:`chunk_limit` characters. The base class handles splitting long input
into sentence-bounded chunks and assembling the result.
"""
from __future__ import annotations

import re
import time
from abc import ABC, abstractmethod


class TranslationEngine(ABC):
    name: str = "abstract"
    # Maximum characters per translation request. Smaller engines (Google) cap
    # around 5000; LLM engines can accept much more but we still chunk to keep
    # per-request latency predictable.
    chunk_limit: int = 4500
    # Pause between sub-chunks to be polite to rate-limited APIs.
    chunk_delay: float = 0.2

    @abstractmethod
    def _translate_chunk(self, text: str) -> str:
        """Translate a single chunk that fits within ``chunk_limit``."""

    def translate(self, text: str) -> str:
        """Translate ``text`` of any length. Returns the original on failure."""
        if not text.strip():
            return text
        if len(text) <= self.chunk_limit:
            return self._safe_translate(text)
        chunks = self._split_text(text)
        out: list[str] = []
        for chunk in chunks:
            out.append(self._safe_translate(chunk))
            if self.chunk_delay:
                time.sleep(self.chunk_delay)
        return " ".join(out)

    def _safe_translate(self, text: str) -> str:
        """Run :meth:`_translate_chunk`; on any error, log and return original."""
        try:
            result = self._translate_chunk(text)
            if self.chunk_delay:
                time.sleep(self.chunk_delay)
            return result if result else text
        except Exception as exc:
            print(f"  [{self.name}] translation error: {exc}")
            return text

    def _split_text(self, text: str) -> list[str]:
        """Split on sentence boundaries, packing chunks up to ``chunk_limit``."""
        sentences = re.split(r"(?<=[.!?])\s+", text)
        chunks: list[str] = []
        current = ""
        for s in sentences:
            if len(current) + len(s) + 1 <= self.chunk_limit:
                current = f"{current} {s}".strip() if current else s
            else:
                if current:
                    chunks.append(current)
                current = s
        if current:
            chunks.append(current)
        return chunks
