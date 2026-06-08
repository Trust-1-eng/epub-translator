"""Translation engines: pluggable strategy for text translation."""
from epub_translator.engines.base import TranslationEngine
from epub_translator.engines.google import GoogleEngine
from epub_translator.engines.deepl import DeepLEngine
from epub_translator.engines.claude import ClaudeEngine


def get_engine(name: str, **kwargs) -> TranslationEngine:
    """Factory: instantiate an engine by name ('google' | 'deepl' | 'claude')."""
    name = name.lower()
    if name == "google":
        return GoogleEngine(**kwargs)
    if name == "deepl":
        return DeepLEngine(**kwargs)
    if name == "claude":
        return ClaudeEngine(**kwargs)
    raise ValueError(f"Unknown engine: {name!r} (use google, deepl, or claude)")


__all__ = [
    "TranslationEngine",
    "GoogleEngine",
    "DeepLEngine",
    "ClaudeEngine",
    "get_engine",
]
