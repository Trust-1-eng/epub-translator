"""EPUB → print-ready PDF pipeline for self-publishers.

Public package interface:
    from epub_translator import epub_utils, pdf_utils
    from epub_translator.engines import GoogleEngine, DeepLEngine, ClaudeEngine
    from epub_translator.steps import translate_html, covers, typography, ...
"""

__version__ = "0.1.0"
